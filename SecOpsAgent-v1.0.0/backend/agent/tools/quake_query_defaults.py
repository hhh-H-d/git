"""Quake 查询默认策略：近一个月 + 仅存活资产，降低积分消耗。"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

# 默认只查近 N 天
RECENT_DAYS = 30
# 单次拉取上限（进一步翻页才继续）
MAX_PAGE_SIZE = 50

_IS_LATEST_RE = re.compile(r"(?:^|[\s(!])is_latest\s*:", re.IGNORECASE)
_TIME_FMT = "%Y-%m-%d %H:%M:%S"


def recent_time_window(*, days: int = RECENT_DAYS) -> tuple[str, str]:
    """返回 UTC 时间窗 (start_time, end_time)，格式 YYYY-MM-DD HH:MM:SS。"""
    end = datetime.now(timezone.utc).replace(microsecond=0)
    start = end - timedelta(days=max(1, int(days)))
    return start.strftime(_TIME_FMT), end.strftime(_TIME_FMT)


def ensure_is_latest(query: str) -> str:
    """查询未含 is_latest 时追加 is_latest:\"true\"（仅存活/最新资产）。"""
    q = (query or "").strip()
    if not q:
        return q
    if _IS_LATEST_RE.search(q):
        return q
    if q.startswith("(") and q.endswith(")"):
        return f'{q} AND is_latest:"true"'
    return f'({q}) AND is_latest:"true"'


def apply_quake_query_defaults(arguments: dict[str, Any], *, days: int = RECENT_DAYS) -> dict[str, Any]:
    """
    为 Quake 调用补齐默认策略：
    - query 自动 AND is_latest:\"true\"
    - 缺省 start_time / end_time → 近 days 天（UTC）
    - size 上限 MAX_PAGE_SIZE
    """
    out = {k: v for k, v in arguments.items() if v is not None}
    query = out.get("query")
    if isinstance(query, str) and query.strip():
        out["query"] = ensure_is_latest(query)

    start_default, end_default = recent_time_window(days=days)
    if not str(out.get("start_time") or "").strip():
        out["start_time"] = start_default
    if not str(out.get("end_time") or "").strip():
        out["end_time"] = end_default

    if "size" in out:
        try:
            out["size"] = min(max(1, int(out["size"])), MAX_PAGE_SIZE)
        except (TypeError, ValueError):
            out["size"] = 20
    return out


def normalize_quake_arguments(kwargs: dict[str, Any]) -> dict[str, Any]:
    """规范化 Quake HTTP 入参（扁平 query/start/size）。"""
    clean = {k: v for k, v in kwargs.items() if v is not None}
    if isinstance(clean.get("query"), str):
        return apply_quake_query_defaults(clean)

    nested = clean.get("params")
    if isinstance(nested, dict):
        out = {**clean}
        out.pop("params", None)
        out.update({k: v for k, v in nested.items() if v is not None})
        return apply_quake_query_defaults(out)

    return apply_quake_query_defaults(clean)
