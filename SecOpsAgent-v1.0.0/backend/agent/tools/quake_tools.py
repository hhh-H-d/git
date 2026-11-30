"""Quake 网络空间测绘 LangChain 工具（HTTP；侦查主路径请用 internet_asset_discovery）。"""

from __future__ import annotations

import json

from langchain.tools import tool

from agent.config import get_settings
from agent.tools.quake_config import get_quake_api_key, quake_api_key_configured
from agent.tools.quake_client import QuakeClient, compact_asset
from agent.tools.quake_query_guard import (
    ALLOWED_DSL_FIELDS,
    PREMIUM_DSL_FIELDS,
    allowed_fields_hint,
)
from agent.tools.registry import register_tool


def _dumps(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


@register_tool("quake_search")
@tool("quake_search")
def quake_search(
    query: str,
    start: int = 0,
    size: int = 20,
    latest: bool = True,
) -> str:
    """使用 360 Quake 搜索互联网资产（等价于 quake_service_data）。

    Args:
        query: Quake DSL 查询语句。中文与含空格内容须用英文双引号，如 title:"后台"。
        start: 分页偏移，默认 0。
        size: 返回数量，默认 20，最大 100。
        latest: 是否仅查最新资产数据（is_latest）。
    """
    size = min(max(1, size), 100)

    try:
        with QuakeClient() as client:
            result = client.search(query, start=start, size=size, latest=latest)
        items = [compact_asset(x) for x in result.get("data", [])]
        pagination = result.get("meta", {}).get("pagination", {})
        return _dumps(
            {
                "ok": True,
                "source": "http",
                "query": query,
                "start": start,
                "size": size,
                "total": pagination.get("total", len(items)),
                "count": len(items),
                "truncated": len(items) >= size,
                "assets": items,
            }
        )
    except Exception as exc:  # noqa: BLE001
        return _dumps({"ok": False, "error": str(exc)})


@register_tool("quake_user_info")
@tool("quake_user_info")
def quake_user_info() -> str:
    """查询 Quake 账户积分与配额信息。"""
    try:
        with QuakeClient() as client:
            data = client.get_user_info()
        return _dumps(
            {
                "ok": True,
                "source": "http",
                "monthly_credit": data.get("credit"),
                "persistent_credit": data.get("persistent_credit"),
                "is_vip": data.get("is_vip", False),
            }
        )
    except Exception as exc:  # noqa: BLE001
        return _dumps({"ok": False, "error": str(exc)})


@register_tool("quake_syntax_help")
@tool("quake_syntax_help")
def quake_syntax_help() -> str:
    """返回 Quake DSL 搜索语法参考（资产侦查查询必读）。"""
    help_text = {
        "basics": {
            "chinese_rule": "中文或含空格的字符串必须用英文双引号包裹，否则会被分词",
            "operators": ["AND", "OR", "NOT", "!()", "port:[80 TO 443]", "port:>=1024"],
        },
        "allowed_fields": {
            "note": "仅允许以下 DSL 字段（调用前会校验，含高级字段将直接拒绝）",
            "fields": list(ALLOWED_DSL_FIELDS),
        },
        "forbidden_fields": {
            "note": "禁止使用（高级会员语法，会 u3025）",
            "fields": sorted(PREMIUM_DSL_FIELDS),
        },
        "core_fields": {
            "ip": "ip:\"1.1.1.1\" / ip:\"1.1.1.0/24\"",
            "port": "port:\"443\" / ports:\"80,443\"",
            "domain": "domain:\"example.com\" / domain:*.example.com",
            "service": "service:\"http\" / services:\"http,ssh\"",
            "cert": "cert:\"example.com\"",
            "app": "app:\"Apache\" / app_version:\"2.4\"",
            "country_cn": "country_cn:\"中国\"",
            "province_cn": "province_cn:\"四川\"",
            "is_latest": "is_latest:\"true\"",
            "transport": "transport:\"tcp\"",
        },
        "mcp_tools": {
            "primary": "quake_service_data",
            "aggregation": "quake_service_aggregation",
            "flat_args": ["query", "start", "size", "start_time", "end_time"],
            "never_wrap_query_in": ["params", "payload", "request"],
        },
        "university_example": {
            "name": "四川工商职业技术学院",
            "domains": ["sctbc.net"],
            "scope_note": "仅 sctbc.net；默认近 30 天 + is_latest 存活资产；优先 1 次 data 查询",
            "queries": [
                "domain:*.sctbc.net",
                "domain:\"sctbc.net\"",
                "domain:*.sctbc.net AND service:\"http\"",
            ],
        },
        "recon_playbook": [
            "domain:*.sctbc.net",
            "（系统自动 AND is_latest:\"true\"，并补近 30 天 start_time/end_time）",
            "仅首屏不足时翻页 1 次；勿拆 http/https/cert 多次查询",
        ],
        "examples": [
            "domain:*.sctbc.net",
            "domain:\"sctbc.net\"",
            "domain:*.sctbc.net AND service:\"http\"",
            "domain:*.sctbc.net AND port:\"443\"",
        ],
        "tips": [
            "侦查主路径：internet_asset_discovery（系统设置 → 测绘凭据）",
            "授权范围：仅 sctbc.net 及其子域",
            "本工具为 HTTP 直连辅助；勿再配置 MCP Quake",
            f"允许字段: {allowed_fields_hint()}",
            "参数示例: {\"query\":\"domain:*.sctbc.net\",\"start\":0,\"size\":30}",
        ],
        "api_key_configured": quake_api_key_configured(),
        "api_key_source": "settings",
    }
    return _dumps(help_text)


QUAKE_TOOLS = [quake_search, quake_user_info, quake_syntax_help]
