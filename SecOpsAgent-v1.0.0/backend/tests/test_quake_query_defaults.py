"""Quake 近一个月存活资产默认策略测试。"""

from __future__ import annotations

import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from agent.tools.quake_query_defaults import (
    MAX_PAGE_SIZE,
    apply_quake_query_defaults,
    ensure_is_latest,
    normalize_quake_arguments,
    recent_time_window,
)


def test_ensure_is_latest_appends() -> None:
    assert 'is_latest:"true"' in ensure_is_latest('domain:*.sctbc.net')
    assert ensure_is_latest('domain:*.sctbc.net AND is_latest:"true"').count("is_latest") == 1


def test_apply_defaults_adds_time_and_latest() -> None:
    out = apply_quake_query_defaults({"query": 'domain:*.sctbc.net', "size": 100})
    assert 'is_latest:"true"' in out["query"]
    assert out["size"] == MAX_PAGE_SIZE
    assert re.match(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", out["start_time"])
    assert re.match(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", out["end_time"])
    start, end = recent_time_window()
    assert out["end_time"] == end
    assert out["start_time"] == start


def test_apply_defaults_keeps_explicit_time() -> None:
    out = apply_quake_query_defaults(
        {
            "query": 'domain:"sctbc.net" AND is_latest:"true"',
            "start_time": "2026-01-01 00:00:00",
            "end_time": "2026-01-31 23:59:59",
        }
    )
    assert out["start_time"] == "2026-01-01 00:00:00"
    assert out["end_time"] == "2026-01-31 23:59:59"
    assert out["query"].count("is_latest") == 1


def test_normalize_quake_arguments_injects_defaults() -> None:
    args = normalize_quake_arguments({"query": 'domain:*.sctbc.net', "start": 0, "size": 20})
    assert 'is_latest:"true"' in args["query"]
    assert "start_time" in args and "end_time" in args
