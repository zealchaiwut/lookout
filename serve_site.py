"""
serve_site.py — local docs server with Resync buttons.

The generated site is still static HTML (file:// works, no JavaScript required
to read). This process is the optional local server: it serves `site/`, injects
a Resync bar into HTML responses, and on POST runs `bin/lookout` then
`render_site.py`.

Usage:
    python3 serve_site.py [--port 8899] [--out site]

Resync is localhost-only. In a target repo it writes only by running
`git pull --ff-only` in the checkout, and only when the checkout is on the
target's snapshot branch (default develop) with no uncommitted tracked changes.
It never stashes, resets or switches branches. Everything else goes to vault/ and site/.
"""
import argparse
import html
import os
import re
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from project_urls import project_url, show_diagrams

REPO_ROOT = Path(__file__).parent
DEFAULT_PORT = 8899
DEFAULT_BIND = "127.0.0.1"

LOCAL_ADDRS = ("127.0.0.1", "::1", "::ffff:127.0.0.1")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]", "::1")
_DISABLED_MARK = b' disabled data-needs-server="1"'


def is_local_client(addr: str) -> bool:
    return addr in LOCAL_ADDRS


def _host_ok(header: str | None) -> bool:
    if not header:
        return False
    host = header.rsplit(":", 1)[0] if not header.endswith("]") and header.count(":") == 1 else header
    return host.lower() in LOCAL_HOSTS


def _origin_ok(headers) -> bool:
    """Reject cross-site POSTs: Origin/Referer, when present, must be same-origin localhost."""
    host = (headers.get("Host") or "").lower()
    for name in ("Origin", "Referer"):
        val = headers.get(name)
        if val is None:
            continue
        u = urlparse(val)
        if u.scheme not in ("http", "https") or (u.netloc or "").lower() != host:
            return False
        if not _host_ok(u.netloc):
            return False
    return True


_PROJECT_RE = re.compile(r"/notes/projects/([^/]+)/")

_login_lock = threading.Lock()
_login_running: set = set()


def _load_targets() -> list[str]:
    try:
        import yaml
        data = yaml.safe_load((REPO_ROOT / "targets.yaml").read_text()) or {}
        return list(data.get("targets", {}).keys())
    except Exception:
        return []


def _run_resync(projects: list[str], options: dict, out_dir: Path, vault_dir: Path | None = None,
                targets_yaml: Path | None = None) -> None:
    """Background-thread body: the run slot is already claimed by the caller."""
    import resync  # noqa: PLC0415
    resync.run(projects, options, vault_dir or REPO_ROOT / "vault", out_dir, targets_yaml, claimed=True)


def _status_json(targets_yaml: Path | None = None) -> dict:
    import resync  # noqa: PLC0415
    st = resync.status()
    if st.get("started"):
        st["signin"] = {}
        for p in st.get("projects", []):
            try:
                import capture  # noqa: PLC0415
                st["signin"][p] = capture.signin_state(p, targets_yaml)
            except Exception:
                pass
    return st


def _trace_project(fs_path: Path, valid_targets):
    """Project from the page path <project>/trace/index.html; None if it cannot be determined."""
    if fs_path.name == "index.html" and fs_path.parent.name == "trace":
        proj = fs_path.parent.parent.name
        if proj in valid_targets:
            return proj
    return None


class Handler(SimpleHTTPRequestHandler):
    out_dir: Path = REPO_ROOT / "site"
    valid_targets: list[str] = []
    vault_dir: Path = REPO_ROOT / "vault"
    targets_yaml: Path | None = None  # None = the repo's targets.yaml

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code: int, body: bytes, content_type: str = "text/html; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _review(self, path: str) -> None:
        """POST /features/<target>/<confirm|merge|rename|dismiss> (localhost only)."""
        import catalog_review  # noqa: PLC0415

        parts = path.split("/")
        if len(parts) != 4 or (parts[3] not in catalog_review.ACTIONS and parts[3] != "batch"):
            self._send(404, b"not found")
            return
        target, action = parts[2], parts[3]
        if target not in self.valid_targets:
            self._send(404, b"unknown target")
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        form = parse_qs(self.rfile.read(min(n, 1048576)).decode("utf-8", "replace"))
        if action == "batch":
            self._review_batch(target, form)
            return
        one = lambda k: (form.get(k) or [""])[0]  # noqa: E731
        arg = (one("into") if action == "merge" else one("label") if action == "rename"
               else form.get("chunk", [""])[0] if action == "undo"
               else (one("answer") + (":" + one("into") if one("answer") == "part" else "")) if action == "answer" else "")
        wants_json = "application/json" in (self.headers.get("Accept") or "")
        try:
            before = catalog_review.review(self.vault_dir, target, one("id"), action, arg)
        except catalog_review.ReviewError as exc:
            self._send(exc.code, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
            return
        except Exception as exc:  # malformed yaml etc.
            self._send(500, f"review failed: {exc}".encode("utf-8"), "text/plain; charset=utf-8")
            return
        self._regen_features()
        if wants_json:
            import json  # noqa: PLC0415
            import features_page  # noqa: PLC0415
            allf = features_page.load(self.vault_dir, target)
            cur = next((f for f in allf if f["id"] == one("id")), {})
            body = {"ok": True, "id": one("id"), "status": cur.get("status", "candidate"),
                    "label": cur.get("label") or one("id"), "undo": before,
                    "counts": features_page.page_counts(allf, self.vault_dir, target)}
            self._send(200, json.dumps(body).encode("utf-8"), "application/json")
            return
        self.send_response(303)
        self.send_header("Location", f"/{target}/features/sort/" if action in ("answer", "rename", "restore")
                         else project_url(target, "features", "sort", absolute=True))
        self.end_headers()

    def _review_batch(self, target: str, form: dict) -> None:
        """POST /features/<target>/batch  action=confirm|dismiss|merge|undo, id=... (repeated)."""
        import catalog_review  # noqa: PLC0415
        import json  # noqa: PLC0415
        import features_page  # noqa: PLC0415

        one = lambda k: (form.get(k) or [""])[0]  # noqa: E731
        action, ids = one("action"), form.get("id", [])
        try:
            if action == "undo":
                catalog_review.restore_batch(self.vault_dir, target, one("chunk"))
                before = None
            else:
                before = catalog_review.review_batch(self.vault_dir, target, ids, action, one("into"))
        except catalog_review.ReviewError as exc:
            self._send(exc.code, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
            return
        except Exception as exc:
            self._send(500, f"review failed: {exc}".encode("utf-8"), "text/plain; charset=utf-8")
            return
        self._regen_features()
        allf = features_page.load(self.vault_dir, target)
        by = {f["id"]: f for f in allf}
        items = [{"id": i, "status": by.get(i, {}).get("status", "candidate"),
                  "label": by.get(i, {}).get("label") or i} for i in dict.fromkeys(ids) if i]
        body = {"ok": True, "action": action, "items": items, "undo": before,
                "counts": features_page.page_counts(allf, self.vault_dir, target)}
        self._send(200, json.dumps(body).encode("utf-8"), "application/json")

    def _decision(self, path: str) -> None:
        """POST /decisions/<target>/<confirm|dismiss> id=<candidate id> (localhost only)."""
        import decision_candidates as dc  # noqa: PLC0415

        parts = path.split("/")
        if len(parts) != 4 or parts[3] not in ("confirm", "dismiss"):
            self._send(404, b"not found")
            return
        target, action = parts[2], parts[3]
        if target not in self.valid_targets:
            self._send(404, b"unknown target")
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        form = parse_qs(self.rfile.read(min(n, 65536)).decode("utf-8", "replace"))
        try:
            dc.review(self.vault_dir, target, (form.get("id") or [""])[0], action)
        except dc.CandidateError as exc:
            self._send(exc.code, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
            return
        except Exception as exc:
            self._send(500, f"review failed: {exc}".encode("utf-8"), "text/plain; charset=utf-8")
            return
        self._regen_features()
        self.send_response(303)
        self.send_header("Location", self._back(target))
        self.end_headers()

    def _question(self, path: str) -> None:
        """POST /questions/<target>/answer feature= question= answer= [supersedes=] (localhost only)."""
        import decision_candidates as dc  # noqa: PLC0415

        parts = path.split("/")
        if len(parts) != 4 or parts[3] != "answer":
            self._send(404, b"not found")
            return
        target = parts[2]
        if target not in self.valid_targets:
            self._send(404, b"unknown target")
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        form = parse_qs(self.rfile.read(min(n, 65536)).decode("utf-8", "replace"))
        one = lambda k: (form.get(k) or [""])[0]  # noqa: E731
        try:
            dc.answer_question(self.vault_dir, target, one("feature"), one("question"),
                               one("answer"), one("supersedes"))
        except dc.CandidateError as exc:
            self._send(exc.code, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
            return
        except Exception as exc:
            self._send(500, f"answer failed: {exc}".encode("utf-8"), "text/plain; charset=utf-8")
            return
        self._regen_features()
        self.send_response(303)
        self.send_header("Location", self._back(target))
        self.end_headers()

    def _finding(self, path: str) -> None:
        """POST /findings/<project>/<id>/<confirm|dismiss> or /findings/<project>/export (localhost only)."""
        import findings  # noqa: PLC0415

        parts = path.split("/")
        if len(parts) == 4 and parts[3] == "export":
            if parts[2] not in self.valid_targets:
                self._send(404, b"unknown target")
                return
            try:
                fp, md = findings.export_confirmed(self.vault_dir, parts[2])
            except Exception as exc:
                self._send(500, f"export failed: {exc}".encode("utf-8"), "text/plain; charset=utf-8")
                return
            body = md.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{fp.name}"')
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if len(parts) != 5 or parts[4] not in findings.ACTIONS:
            self._send(404, b"not found")
            return
        project, fid, action = parts[2], parts[3], parts[4]
        if project not in self.valid_targets:
            self._send(404, b"unknown target")
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        form = parse_qs(self.rfile.read(min(n, 65536)).decode("utf-8", "replace")) if n else {}
        try:
            status = findings.review(self.vault_dir, project, fid, action)
        except findings.FindingError as exc:
            self._send(exc.code, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
            return
        except Exception as exc:
            self._send(500, f"review failed: {exc}".encode("utf-8"), "text/plain; charset=utf-8")
            return
        if form.get("redirect"):  # plain form post (no JavaScript): rebuild the page, go back to it
            self._regen_features()
            self.send_response(303)
            self.send_header("Location", project_url(project, "findings", frag=fid, absolute=True))
            self.end_headers()
            return
        import json  # noqa: PLC0415
        self._send(200, json.dumps({"ok": True, "id": fid, "status": status}).encode("utf-8"),
                   "application/json")

    def _build_diagram(self, path: str) -> None:
        """POST /build/diagram/<project>/<kind>/<id> (localhost only): rebuild one diagram + the index."""
        import diagrams_index as di  # noqa: PLC0415
        import render_site as rs  # noqa: PLC0415

        parts = path.split("/")
        if len(parts) != 6 or parts[4] not in ("screen", "feature", "system"):
            self._send(404, b"not found")
            return
        proj, kind, did = parts[3], parts[4], parts[5]
        if proj not in self.valid_targets:
            self._send(404, b"unknown target")
            return
        try:
            if kind == "system" and did != "system" or kind != "system" and f"{kind}-{did}.html" not in di.valid_ids(self.vault_dir, proj, self.targets_yaml):
                self._send(404, b"unknown diagram")
                return
            notes = rs.collect_notes(self.vault_dir)
            tree = rs.build_tree(notes)
            config = rs.load_targets_config(self.targets_yaml)
            sections = rs.build_section_map(self.vault_dir, notes, tree, config)
            rs.write_diagrams(self.vault_dir, self.out_dir, config, sections, proj, self.targets_yaml, only=(kind, did),
                             sidebar_fn=rs.make_sidebar_fn(self.vault_dir, notes, tree))
        except Exception as exc:
            self._send(500, f"build failed: {exc}".encode("utf-8"), "text/plain; charset=utf-8")
            return
        self.send_response(303)
        self.send_header("Location", project_url(proj, "diagrams", frag="system" if kind == "system" else f"{kind}-{did}", absolute=True))
        self.end_headers()

    def _wiki_write(self, path: str) -> None:
        """POST /wiki/<project>/<feature>/write (localhost only): run only the wiki stages for one feature."""
        import json  # noqa: PLC0415
        parts = path.split("/")
        if len(parts) != 5 or parts[4] != "write":
            self._send(404, b"not found")
            return
        proj, fid = parts[2], parts[3]
        if proj not in self.valid_targets:
            self._send(404, b"unknown target")
            return
        try:
            import wiki_page  # noqa: PLC0415
            if not any(f["id"] == fid for f in wiki_page.confirmed_features(self.vault_dir, proj)):
                self._send(404, b"not a confirmed feature")
                return
            import resync  # noqa: PLC0415
            ok, note = resync.write_wiki(proj, fid, self.vault_dir, self.targets_yaml)
            if ok:
                import render_site  # noqa: PLC0415
                render_site.generate_site(self.vault_dir, self.out_dir, self.targets_yaml)
        except Exception as exc:
            self._send(500, f"write failed: {exc}".encode("utf-8"), "text/plain; charset=utf-8")
            return
        if "application/json" in (self.headers.get("Accept") or ""):
            self._send(200 if ok else 422, json.dumps({"ok": ok, "id": fid, "note": note}).encode("utf-8"),
                       "application/json")
            return
        self.send_response(303)
        self.send_header("Location", project_url(proj, "wiki", fid if ok else None, absolute=True))
        self.end_headers()

    def _back(self, target: str) -> str:
        """Return to the page the form was on when the Referer is local, else /."""
        ref = urlparse(self.headers.get("Referer") or "")
        own = ref.path.startswith(f"/{target}/wiki/") and ref.path.endswith(".html")  # per-project wiki (#202)
        if (ref.path.startswith("/notes/projects/") or own) and "//" not in ref.path:
            return ref.path + ("#" + ref.fragment if ref.fragment else "")
        return "/"

    def _regen_features(self) -> None:
        try:
            import render_site  # noqa: PLC0415
            render_site.generate_site(self.vault_dir, self.out_dir)
        except Exception as exc:
            sys.stderr.write(f"re-render failed: {exc}\n")

    def _glossary(self, path: str) -> None:
        """POST /glossary/<project>/<confirm|edit|hide|show> term= [definition=] (localhost only)."""
        import glossary  # noqa: PLC0415
        parts = path.split("/")
        if len(parts) != 4 or parts[3] not in glossary.ACTIONS or parts[2] not in self.valid_targets:
            self._send(404, b"not found")
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        form = parse_qs(self.rfile.read(min(n, 65536)).decode("utf-8", "replace")) if n else {}
        one = lambda k: (form.get(k) or [""])[0]  # noqa: E731
        try:
            st = glossary.review(self.vault_dir, parts[2], one("term"), parts[3], one("definition"))
        except ValueError as exc:
            self._send(400, str(exc).encode("utf-8"), "text/plain; charset=utf-8")
            return
        self._regen_features()
        self.send_response(303)
        self.send_header("Location", f"/{parts[2]}/glossary.html#{glossary._slug(one('term'))}")
        self.end_headers()

    def do_POST(self):
        if not is_local_client(self.client_address[0]) or not _host_ok(self.headers.get("Host")):
            self._send(403, b"localhost only")
            return
        if not _origin_ok(self.headers):
            self._send(403, b"cross-origin request rejected")
            return
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path.startswith("/features/"):
            self._review(path)
            return
        if path.startswith("/build/diagram/"):
            self._build_diagram(path)
            return
        if path.startswith("/decisions/"):
            self._decision(path)
            return
        if path.startswith("/wiki/"):
            self._wiki_write(path)
            return
        if path.startswith("/glossary/"):
            self._glossary(path)
            return
        if path.startswith("/findings/"):
            self._finding(path)
            return
        if path.startswith("/questions/"):
            self._question(path)
            return
        if path.startswith("/login/"):
            self._login(path.split("/", 2)[2])
            return
        if path == "/resync":
            target = None
        elif path.startswith("/resync/"):
            target = path.split("/", 2)[2]
            if target not in self.valid_targets:
                self._send(404, b"unknown target")
                return
        else:
            self._send(404, b"not found")
            return

        import resync  # noqa: PLC0415
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        form = parse_qs(self.rfile.read(min(n, 65536)).decode("utf-8", "replace")) if n else {}
        one = lambda k: (form.get(k) or [""])[0]  # noqa: E731
        projects = list(self.valid_targets) if (target is None or one("scope") == "all") else [target]
        options = {"capture": one("capture") == "1", "phone": one("sizes") != "desktop",
                   "llm": one("llm") == "1"}
        if one("sizes_present") and one("sizes") != "1":
            options["phone"] = False
        wants_json = "application/json" in (self.headers.get("Accept") or "")
        started = resync.begin(projects, options)  # one run at a time: a second start joins the first
        if started:
            threading.Thread(target=_run_resync, args=(projects, options, self.out_dir, self.vault_dir,
                                                       self.targets_yaml), daemon=True).start()
        if wants_json:
            import json  # noqa: PLC0415
            self._send(202 if started else 409,
                       json.dumps({"started": started, "running": True}).encode("utf-8"), "application/json")
            return
        self.send_response(303)
        self.send_header("Location", "/resync-status")
        self.end_headers()

    def _login(self, project: str):
        """POST /login/<project>: open the visible UAT login window (localhost only)."""
        if project not in self.valid_targets:
            self._send(404, b"unknown target")
            return
        with _login_lock:
            if project in _login_running:
                self._send(409, b"login already in progress")
                return
            _login_running.add(project)

        def run():
            try:
                import capture
                capture.login(project)
            except Exception as exc:
                sys.stderr.write(f"login failed: {type(exc).__name__}\n")
            finally:
                with _login_lock:
                    _login_running.discard(project)
        threading.Thread(target=run, daemon=True).start()
        self._send(202, b"login window opening")

    def _trace_page(self, fs_path: Path, q: str):
        """<project>/trace/index.html with the server-side symptom answer for ?q= (None: serve the static page)."""
        try:
            import trace_view as tv
            vault = getattr(self, "vault_dir", None) or REPO_ROOT / "vault"
            proj = _trace_project(fs_path, self.valid_targets)
            if proj is None:
                return None
            graphs = tv.map_view.load_graphs(vault, proj)
            results = tv.render_trace_results(graphs, q, tv.search_extras(vault, proj, graphs))
            page = fs_path.read_text(encoding="utf-8")
            page = re.sub(r'(<input type="search" name="q" value=")[^"]*"',
                          lambda m: m.group(1) + html.escape(q, quote=True) + '"', page, count=1)
            page = page.replace("</form>", "</form>" + results, 1)
            return page.replace(_DISABLED_MARK.decode(), "").encode()
        except Exception:
            return None

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.rstrip("/") == "/resync/status":
            import json  # noqa: PLC0415
            self._send(200, json.dumps(_status_json(self.targets_yaml)).encode("utf-8"), "application/json")
            return
        if parsed.path.rstrip("/") == "/resync-status":
            import resync  # noqa: PLC0415
            st = resync.status()
            projs = st.get("projects") or []
            nxt = f"/notes/projects/{projs[0]}/situation.html" if len(projs) == 1 else "/"
            self._send(200, resync.render_status_page(st, nxt))
            return

        # Serve static files; inject the resync bar into HTML.
        rel = parsed.path.lstrip("/") or "index.html"
        fs_path = (self.out_dir / rel).resolve()
        try:
            fs_path.relative_to(self.out_dir.resolve())
        except ValueError:
            self._send(403, b"forbidden")
            return
        _dm = re.fullmatch(r"([^/]+)/diagrams(/[^/]*)?", rel)
        if _dm and _dm.group(1) in self.valid_targets and not show_diagrams():  # #252
            self.send_response(302)
            self.send_header("Location", project_url(_dm.group(1), "map", absolute=True))
            self.end_headers()
            return
        if fs_path.is_dir():
            fs_path = fs_path / "index.html"
        if not fs_path.is_file():
            m = re.fullmatch(r"([^/]+)/diagrams/[^/]+", rel)
            if m and m.group(1) in self.valid_targets:  # a missing diagram is a card, never a 404
                frag = Path(rel).stem
                self.send_response(302)
                self.send_header("Location", project_url(m.group(1), "diagrams", frag=frag, absolute=True))
                self.end_headers()
                return
            self._send(404, b"not found")
            return

        if re.fullmatch(r"[^/]+/trace(/index\.html)?/?", rel) and "q" in parse_qs(parsed.query):
            if _trace_project(fs_path, self.valid_targets) is None:
                self._send(400, b"cannot determine the project for this trace page")
                return
            page = self._trace_page(fs_path, parse_qs(parsed.query)["q"][0])
            if page is not None:
                self._send(200, page)
                return

        data = fs_path.read_bytes()
        ctype = self.guess_type(str(fs_path))
        if fs_path.suffix.lower() == ".html":
            data = data.replace(_DISABLED_MARK, b"")  # review buttons live under the server
            ctype = "text/html; charset=utf-8"
        self._send(200, data, ctype)


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the lookout HTML site")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--bind", default=DEFAULT_BIND)
    parser.add_argument("--out", default=str(REPO_ROOT / "site"))
    parser.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    args = parser.parse_args()

    out_dir = Path(args.out).resolve()
    if not (out_dir / "index.html").exists():
        print(f"No site at {out_dir}. Run: python3 render_site.py", file=sys.stderr)
        return 1

    Handler.out_dir = out_dir
    Handler.valid_targets = _load_targets()
    Handler.vault_dir = Path(args.vault).resolve()
    # SimpleHTTPRequestHandler uses cwd for translation; we serve via out_dir
    # directly in do_GET, so chdir is unnecessary.

    server = ThreadingHTTPServer((args.bind, args.port), Handler)
    print(f"lookout site: http://{args.bind}:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    return 0


if __name__ == "__main__":
    os.chdir(REPO_ROOT)
    sys.exit(main())
