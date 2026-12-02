"""#130: label-matched seeding must not pick alembic migration files."""
import trace_graph


def _mod(*names):
    return {"functions": [{"name": n} for n in names]}


def test_alembic_versions_not_seeds():
    index = {"python": {"modules": {
        "alembic/versions/k4_add_training_load_snapshots.py": _mod("upgrade", "training_load"),
        "alembic/helpers.py": _mod("table_exists"),
        "backend/services/training_load.py": _mod("current_load"),
    }}}
    seeds, how = trace_graph.seed_files({"id": "training-load", "label": "Training Load"}, index)
    assert how == "label"
    assert seeds == ["backend/services/training_load.py"]


def test_module_filename_match_outranks_function_name_matches():
    index = {"python": {"modules": {
        "backend/main.py": _mod(*[f"get_training_{i}_load" for i in range(5)]),
        "backend/services/training_load.py": _mod("current_load"),
    }}}
    seeds, _ = trace_graph.seed_files({"id": "training-load", "label": "Training Load"}, index)
    assert seeds[0] == "backend/services/training_load.py"
