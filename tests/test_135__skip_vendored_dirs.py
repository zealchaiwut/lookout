"""#135 adapter gap: backup virtualenvs (venv.bak-*) must not be indexed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from extractors import registry
from extractors.profile import is_skipped_dir


def test_135__skipped_names():
    for n in ("venv", "venv.bak-20261130", ".venv", "flows.bak-1", "node_modules"):
        assert is_skipped_dir(n)
    for n in ("app", "services", "venture"):
        assert not is_skipped_dir(n)


def test_135__backup_venv_not_indexed(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "m.py").write_text("def real():\n    return 1\n")
    bak = tmp_path / "venv.bak-20261130" / "lib"
    bak.mkdir(parents=True)
    (bak / "vendored.py").write_text("def vendored():\n    return 1\n")
    idx = registry.run_adapters(tmp_path)
    assert "vendored" not in str(idx)
    assert "real" in str(idx)


def test_135__set_constants_serialise(tmp_path):
    import json
    (tmp_path / "m.py").write_text("STATES = {'b', 'a'}\n")
    out = tmp_path / "out"
    out.mkdir()
    registry.write_code_index(tmp_path, out)
    data = json.loads((out / "code_index.json").read_text())
    vals = [c["value"] for c in data["python"]["constants"]]
    assert ["a", "b"] in vals


def test_135__bytes_and_tuple_keys_serialise(tmp_path):
    import json
    (tmp_path / "m.py").write_text("A = b'x'\nB = {(1, 2): 'v'}\n")
    out = tmp_path / "out"
    out.mkdir()
    registry.write_code_index(tmp_path, out)
    json.loads((out / "code_index.json").read_text())
