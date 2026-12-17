"""Profile adapter: works on any repo (languages, manifests, frameworks)."""
import json
import os
import re
from collections import Counter
from pathlib import Path

from extractors.base import Adapter

_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist",
              "build", ".next", "target", ".tox", ".mypy_cache"}
_SKIP_PREFIXES = ("venv", ".venv")


def is_skipped_dir(name: str) -> bool:
    """True for vendored/backup dirs: venv.bak-*, .venv-old, flows.bak-*, ..."""
    return (name in _SKIP_DIRS or name.startswith(_SKIP_PREFIXES)
            or ".bak" in name)

_LANGS = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
    ".mjs": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".java": "Java",
    ".kt": "Kotlin", ".swift": "Swift", ".php": "PHP", ".cs": "C#",
    ".c": "C", ".h": "C", ".cpp": "C++", ".html": "HTML", ".css": "CSS",
    ".sh": "Shell", ".sql": "SQL",
}

_MANIFESTS = ["package.json", "pyproject.toml", "requirements.txt", "setup.py",
              "Pipfile", "go.mod", "Cargo.toml", "Gemfile", "pom.xml",
              "build.gradle", "composer.json", "Dockerfile"]

_FRAMEWORKS = {
    "fastapi": "FastAPI", "flask": "Flask", "django": "Django",
    "starlette": "Starlette", "sqlalchemy": "SQLAlchemy", "pytest": "pytest",
    "react": "React", "next": "Next.js", "vue": "Vue", "svelte": "Svelte",
    "express": "Express", "@angular/core": "Angular", "vite": "Vite",
    "gin-gonic/gin": "Gin", "rails": "Rails", "actix-web": "Actix",
    "axum": "Axum", "spring-boot": "Spring Boot",
}


def _walk(repo: Path):
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if not is_skipped_dir(d)]
        for f in files:
            yield Path(root) / f


def _frameworks_in(manifest: Path) -> set:
    try:
        text = manifest.read_text(errors="replace")
    except OSError:
        return set()
    names = set()
    if manifest.name == "package.json":
        try:
            data = json.loads(text)
            deps = {}
            for k in ("dependencies", "devDependencies", "peerDependencies"):
                deps.update(data.get(k) or {})
            keys = {k.lower() for k in deps}
        except (ValueError, AttributeError):
            keys = set()
        for key, label in _FRAMEWORKS.items():
            if key in keys:
                names.add(label)
        return names
    low = text.lower()
    for key, label in _FRAMEWORKS.items():
        if re.search(rf"(?<![\w@/-]){re.escape(key)}(?![\w-])", low):
            names.add(label)
    return names


class ProfileAdapter(Adapter):
    name = "profile"

    def detect(self, repo_path: Path) -> bool:
        return True

    def extract(self, repo_path: Path) -> dict:
        repo = Path(repo_path)
        langs = Counter()
        manifests = []
        frameworks = set()
        for p in _walk(repo):
            lang = _LANGS.get(p.suffix.lower())
            if lang:
                langs[lang] += 1
            if p.name in _MANIFESTS:
                manifests.append(str(p.relative_to(repo)))
                frameworks |= _frameworks_in(p)
        return {"profile": {
            "languages": dict(langs.most_common()),
            "manifests": sorted(manifests),
            "frameworks": sorted(frameworks),
        }}
