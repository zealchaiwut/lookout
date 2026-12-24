"""Every UAT address in the real targets.yaml passes the production guard (#287)."""
import sys
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA = yaml.safe_load((ROOT / "targets.yaml").read_text())
# Commander, perf-coach and Lookout PRD on the Mac mini.
PRD_PORTS = {8000, 9000, 8899}


def test_prd_ports_are_refused():
    assert PRD_PORTS <= set(DATA["production_ports"])


def test_no_uat_block_points_at_production():
    ports = {n: urlparse(t["uat"]["base_url"]).port for n, t in DATA["targets"].items() if t.get("uat")}
    assert set(ports) >= {"commander", "perf-coach", "viral-radar", "lookout"}
    assert not PRD_PORTS & set(ports.values()), ports
