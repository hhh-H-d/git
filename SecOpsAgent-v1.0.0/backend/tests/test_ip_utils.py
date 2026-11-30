"""IP 补零规范化测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from agent.tools.ip_utils import normalize_dotted_ip, normalize_ip_fields


def test_normalize_dotted_ip() -> None:
    assert normalize_dotted_ip("010.100.004.101") == "10.100.4.101"
    assert normalize_dotted_ip("192.168.010.051") == "192.168.10.51"
    assert normalize_dotted_ip("10.100.4.101") == "10.100.4.101"
    assert normalize_dotted_ip("not-an-ip") == "not-an-ip"


def test_normalize_ip_fields() -> None:
    rec = {"ips": [{"addr": "010.100.004.101"}], "ip": "192.168.010.051"}
    out = normalize_ip_fields(rec)
    assert out["ips"][0]["addr"] == "10.100.4.101"
    assert out["ip"] == "192.168.10.51"
