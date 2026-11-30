"""Quake API 错误码解析。"""

from __future__ import annotations

import json
import re
from typing import Any


QUAKE_ERROR_HINTS: dict[str, str] = {
    "u3025": "查询含高级会员 DSL；请改用 domain/cert/port/service 等允许字段。",
    "q2001": "include 筛选字段无效；搜索接口勿传 include，使用默认返回字段。",
    "q3005": "API 调用过于频繁，等待数秒后重试。",
    "q3001": "查询语法错误，检查 DSL 引号与 AND/OR 写法。",
}


def _extract_code_message(text: str) -> tuple[str | None, str | None]:
    raw = (text or "").strip()
    if not raw:
        return None, None
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            code = data.get("code")
            msg = data.get("message")
            return (str(code) if code is not None else None), (str(msg) if msg else None)
    except json.JSONDecodeError:
        pass
    m = re.search(r"code:\s*([a-z]\d+)", raw, re.I)
    code = m.group(1) if m else None
    m2 = re.search(r"msg:\s*(.+)$", raw, re.I)
    msg = m2.group(1).strip() if m2 else None
    if code and code in raw:
        return code, msg
    if "u3025" in raw:
        return "u3025", msg
    if "q3005" in raw:
        return "q3005", msg
    if "q2001" in raw:
        return "q2001", msg
    return None, None


def format_quake_api_error(code: Any, message: Any | None = None) -> str:
    code_s = str(code or "").strip()
    msg_s = (str(message).strip() if message else "") or ""
    parts = [f"Quake API 错误 code={code_s}"]
    if msg_s and msg_s.lower() != "none":
        parts.append(msg_s)
    hint = QUAKE_ERROR_HINTS.get(code_s)
    if hint:
        parts.append(hint)
    return " · ".join(parts)


def append_quake_hint(text: str) -> str:
    """为 MCP/HTTP 返回文本附加 Quake API 错误说明。"""
    code, msg = _extract_code_message(text)
    if not code:
        return text
    hint = format_quake_api_error(code, msg)
    if hint in text:
        return text
    return f"{text}\n\n{hint}"
