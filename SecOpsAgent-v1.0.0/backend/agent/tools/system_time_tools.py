"""系统时间工具（Linux / macOS / Windows，纯 Python 标准库）。"""

from __future__ import annotations

import json
import platform
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from langchain.tools import tool

from agent.tools.registry import register_tool


def _resolve_tz(name: str) -> ZoneInfo | timezone:
    key = (name or "local").strip().lower()
    if key in {"local", "system", ""}:
        return datetime.now().astimezone().tzinfo or timezone.utc
    if key in {"utc", "gmt", "z"}:
        return timezone.utc
    try:
        return ZoneInfo(name.strip())
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"未知时区: {name}。可用 local、utc 或 IANA 名称如 Asia/Shanghai") from exc


def _format_payload(now: datetime, *, fmt: str) -> dict[str, object]:
    fmt_key = (fmt or "full").strip().lower()
    base = {
        "ok": True,
        "platform": platform.system(),
        "timezone": str(now.tzinfo),
        "iso8601": now.isoformat(timespec="seconds"),
        "datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "weekday": now.strftime("%A"),
        "unix": int(now.timestamp()),
    }
    if fmt_key == "full":
        return base
    if fmt_key in base:
        return {"ok": True, "value": base[fmt_key], "timezone": base["timezone"]}
    if fmt_key == "iso":
        return {"ok": True, "value": base["iso8601"], "timezone": base["timezone"]}
    raise ValueError(f"不支持的 fmt: {fmt}。可选: full, iso, iso8601, datetime, date, time, unix, weekday")


@register_tool("system_time")
@tool("system_time")
def system_time(timezone_name: str = "local", fmt: str = "full") -> str:
    """获取当前系统时间（跨平台：Linux / macOS / Windows）。

    Args:
        timezone_name: local（系统本地时区）、utc，或 IANA 时区如 Asia/Shanghai。
        fmt: 输出格式 — full（默认，含多种格式）、iso、datetime、date、time、unix。
    """
    tz = _resolve_tz(timezone_name)
    now = datetime.now(tz=tz)
    payload = _format_payload(now, fmt=fmt)
    payload["local_offset"] = now.strftime("%z")
    payload["monotonic_ms"] = int(time.monotonic() * 1000)
    return json.dumps(payload, ensure_ascii=False, indent=2)
