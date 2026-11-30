"""互联网资产测绘测试。"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import pytest

from agent.asset_discovery.internet import (
    AUTHORIZED_DOMAIN,
    AssetRecord,
    _group_records,
    normalize_authorized_domain,
    run_internet_discovery,
)


def test_normalize_authorized_domain() -> None:
    assert normalize_authorized_domain(None) == "sctbc.net"
    assert normalize_authorized_domain("www.sctbc.net") == "sctbc.net"
    assert normalize_authorized_domain("*.sctbc.net") == "sctbc.net"
    with pytest.raises(ValueError, match="超出授权"):
        normalize_authorized_domain("sctbc.edu.cn")
    with pytest.raises(ValueError, match="超出授权"):
        normalize_authorized_domain("example.com")


def test_group_records_by_ip() -> None:
    hosts = _group_records(
        [
            AssetRecord(ip="1.1.1.1", hostname="a.sctbc.net", port=443, title="A"),
            AssetRecord(ip="1.1.1.1", port=80, title="A"),
            AssetRecord(ip="2.2.2.2", hostname="b.sctbc.net", port=22),
        ]
    )
    assert len(hosts) == 2
    h1 = next(h for h in hosts if h.address == "1.1.1.1")
    assert {p["port"] for p in h1.ports} == {80, 443}
    assert h1.hostname == "a.sctbc.net"


def test_run_internet_discovery_calls_quake(monkeypatch) -> None:
    monkeypatch.setattr(
        "agent.asset_discovery.internet._quake_api_key",
        lambda: "test-token",
    )

    class _Resp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "code": 0,
                "data": [
                    {
                        "ip": "8.8.8.8",
                        "port": 443,
                        "domain": "www.sctbc.net",
                        "service": {"name": "http", "http": {"title": "Portal"}},
                    }
                ],
            }

    class _Client:
        def __init__(self, *a, **k):  # noqa: ANN002, ANN003
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):  # noqa: ANN002
            return False

        def post(self, url, headers=None, json=None):  # noqa: ANN001
            assert "quake_service" in url
            # 仅 query/start/size，禁止旧链路的 include / 时间窗
            assert json["query"] == f'domain:"{AUTHORIZED_DOMAIN}"'
            assert set(json.keys()) == {"query", "start", "size"}
            assert "include" not in json
            assert "start_time" not in json
            assert "end_time" not in json
            assert "latest" not in json
            return _Resp()

    with patch("agent.asset_discovery.internet.httpx.Client", _Client):
        hosts = run_internet_discovery(AUTHORIZED_DOMAIN, "quake", max_pages=1, page_size=10)
    assert len(hosts) == 1
    assert hosts[0].address == "8.8.8.8"
    assert hosts[0].hostname == "www.sctbc.net"


def test_internet_asset_discovery_tool_registers() -> None:
    from agent.tools import get_tool

    assert get_tool("internet_asset_discovery") is not None
    assert get_tool("internet_discovery_sources") is not None
