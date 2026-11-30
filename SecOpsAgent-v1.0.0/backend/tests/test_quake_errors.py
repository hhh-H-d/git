"""Quake 错误码解析测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from agent.tools.quake_errors import append_quake_hint, format_quake_api_error


def test_format_quake_api_error_with_message() -> None:
    msg = format_quake_api_error("u3025", "您使用的语法，需升级高级会员使用")
    assert "u3025" in msg
    assert "高级会员" in msg
    assert "owner" not in msg


def test_append_hint_on_mcp_error() -> None:
    raw = "Error calling tool 'quake_service_aggregation': 接口返回异常 code: u3025, msg: None"
    out = append_quake_hint(raw)
    assert "u3025" in out
    assert "高级字段" not in out
