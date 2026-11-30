"""互联网资产测绘 Agent 工具。"""

from __future__ import annotations

import json
from pathlib import Path

from langchain.tools import tool

from agent.asset_discovery.internet import (
    AUTHORIZED_DOMAIN,
    normalize_authorized_domain,
    run_internet_discovery,
)
from agent.tools.registry import register_tool
from agent.tools.workspace import get_workspace


def _dumps(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


@register_tool("internet_asset_discovery")
@tool("internet_asset_discovery")
def internet_asset_discovery(
    source: str = "quake",
    max_pages: int = 2,
    page_size: int = 50,
) -> str:
    """对授权域名执行互联网资产测绘（Hunter / FOFA / Quake），返回聚合主机列表。

    目标域名固定为 sctbc.net，不可改为其他域名。
    """
    try:
        domain = normalize_authorized_domain(AUTHORIZED_DOMAIN)
        hosts = run_internet_discovery(
            domain,
            source=source,
            max_pages=max_pages,
            page_size=page_size,
        )
        payload = {
            "ok": True,
            "domain": domain,
            "source": (source or "quake").strip().lower(),
            "host_count": len(hosts),
            "hosts": [h.to_dict() for h in hosts],
        }
        try:
            ws = get_workspace()
            out_dir = ws.root / "discovery"
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / f"{payload['source']}-{domain}.json"
            out_file.write_text(_dumps(payload), encoding="utf-8")
            payload["output_file"] = str(out_file)
        except Exception:  # noqa: BLE001
            pass
        return _dumps(payload)
    except Exception as exc:  # noqa: BLE001
        return _dumps({"ok": False, "domain": AUTHORIZED_DOMAIN, "error": str(exc)})


@register_tool("internet_discovery_sources")
@tool("internet_discovery_sources")
def internet_discovery_sources() -> str:
    """列出可用的互联网测绘平台与授权域名。"""
    return _dumps(
        {
            "ok": True,
            "authorized_domain": AUTHORIZED_DOMAIN,
            "sources": ["quake", "hunter", "fofa"],
            "default_source": "quake",
            "credentials": {
                "quake": "系统设置 → 测绘凭据（Quake API Key）",
                "hunter": "系统设置 → 测绘凭据（Hunter API Key）",
                "fofa": "系统设置 → 测绘凭据（FOFA 邮箱 + API Key）",
            },
        }
    )
