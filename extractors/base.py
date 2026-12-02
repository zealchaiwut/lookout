"""Adapter interface for code extractors.

An adapter has a ``name``, ``detect(repo_path) -> bool`` and
``extract(repo_path) -> dict``. The returned dict is merged top-level into
code_index.json by the registry.
"""
from pathlib import Path


class Adapter:
    name = "base"

    def detect(self, repo_path: Path) -> bool:
        raise NotImplementedError

    def extract(self, repo_path: Path) -> dict:
        raise NotImplementedError
