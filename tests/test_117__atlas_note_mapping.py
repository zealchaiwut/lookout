"""Issue #117 — every atlas note is either mapped to a feature or listed unmapped."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import atlas_map as am  # noqa: E402
import features_page as fp  # noqa: E402

FEATS = """\
features:
- id: strava-sync
  label: Strava sync
  status: confirmed
- id: training-load
  label: Training load
  status: confirmed
  files: [load.py]
- id: old
  label: Old thing
  status: dismissed
"""


def _vault(tmp_path):
    v = tmp_path / "vault"
    t = v / "projects" / "t"
    (t / "atlas").mkdir(parents=True)
    (t / "features.yaml").write_text(FEATS)

    def note(slug, title, files):
        (t / "atlas" / f"{slug}.md").write_text(
            f"---\nfeature: {title}\nfiles_read:\n" +
            "".join(f"  - {f}\n" for f in files) + "traced: x\nstale: false\n---\nbody\n")
    note("strava-sync", "Strava sync", [])                 # slug
    note("garmin-x", "Strava Sync", [])                    # title
    note("ctl-calibration", "CTL calibration", ["src/load.py"])  # files
    note("random-thing", "Random thing", ["zzz.py"])       # unmapped
    note("old", "Old thing", [])                           # dismissed target -> unmapped
    (t / "atlas" / "index.md").write_text("# Atlas Index\n")
    return v


def test_117__every_note_mapped_or_unmapped(tmp_path):
    v = _vault(tmp_path)
    r = am.run(v, "t")
    mapped = {n["note"] for ns in r["mapped"].values() for n in ns}
    unmapped = {u["note"] for u in r["unmapped"]}
    assert mapped | unmapped == {"strava-sync", "garmin-x", "ctl-calibration", "random-thing", "old"}
    assert not mapped & unmapped
    assert r["total"] == 5


def test_117__matching_by_slug_title_files(tmp_path):
    r = am.run(_vault(tmp_path), "t")
    assert {n["note"] for n in r["mapped"]["strava-sync"]} == {"strava-sync", "garmin-x"}
    assert [n["note"] for n in r["mapped"]["training-load"]] == ["ctl-calibration"]
    assert {u["note"] for u in r["unmapped"]} == {"random-thing", "old"}


def test_117__nothing_deleted_or_catalog_modified(tmp_path):
    v = _vault(tmp_path)
    before = sorted(p.name for p in (v / "projects/t/atlas").iterdir())
    am.run(v, "t")
    assert sorted(p.name for p in (v / "projects/t/atlas").iterdir()) == before
    assert (v / "projects/t/features.yaml").read_text() == FEATS
    assert yaml.safe_load((v / "projects/t/atlas-map.yaml").read_text())["total"] == 5


def test_117__features_page_lists_subentries_and_unmapped(tmp_path):
    v = _vault(tmp_path)
    am.run(v, "t")
    html = fp.render_body(v, ["t"], [])
    assert "Atlas notes" in html and "garmin-x" in html
    assert "Unmapped atlas notes" in html and "random-thing" in html
