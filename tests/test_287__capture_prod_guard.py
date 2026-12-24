import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import capture  # noqa: E402


def _cfg(url, account=None):
    uat = {"base_url": url}
    if account:
        uat["login"] = {"account": account}
    return {"uat": uat}


def test_287__prod_host_refused():
    with pytest.raises(capture.CaptureRefused):
        capture.check_allowed({"production_hosts": ["app.example.com"]}, _cfg("https://app.example.com"))


def test_287__prod_port_refused_by_default():
    with pytest.raises(capture.CaptureRefused, match="production port"):
        capture.check_allowed({}, _cfg("http://localhost:8000"))


def test_287__uat_port_allowed():
    capture.check_allowed({}, _cfg("http://localhost:8001"))


@pytest.mark.parametrize("acct", ["owner", "zeal"])
def test_287__owner_account_refused(acct):
    c = _cfg("http://localhost:9001")
    c["uat"]["login"] = {"account": acct}
    with pytest.raises(capture.CaptureRefused, match="test account"):
        capture.check_allowed({}, c)


def test_287__test_account_allowed():
    capture.check_allowed({}, _cfg("http://localhost:9001", "lookout-test"))
