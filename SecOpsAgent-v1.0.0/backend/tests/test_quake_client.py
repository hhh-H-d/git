"""Quake compact_asset 测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from agent.tools.quake_client import compact_asset


def test_compact_asset_nested_service() -> None:
    item = {
        "ip": "1.2.3.4",
        "port": 443,
        "domain": "tw.sctbc.edu.cn",
        "hostname": "",
        "transport": "tcp",
        "org": "China Telecom",
        "location": {"country_cn": "中国", "province_cn": "四川省"},
        "service": {
            "name": "http/ssl",
            "http": {
                "host": "tw.sctbc.edu.cn",
                "title": "团委",
                "status_code": 200,
            },
        },
        "components": [{"product_name_en": "JAVA", "version": "8"}],
    }
    out = compact_asset(item)
    assert out["ip"] == "1.2.3.4"
    assert out["host"] == "tw.sctbc.edu.cn"
    assert out["title"] == "团委"
    assert out["status_code"] == 200
    assert out["app"] == "JAVA"
    assert out["service"] == "http/ssl"
    assert out["province"] == "四川省"
