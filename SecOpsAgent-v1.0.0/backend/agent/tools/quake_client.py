"""360 Quake API 客户端。"""

from __future__ import annotations

from typing import Any

import httpx

from agent.config import get_settings


class QuakeClient:
    """Quake 网络空间测绘 HTTP API 封装。"""

    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        cfg = get_settings()
        from agent.tools.quake_config import get_quake_api_key

        self.api_key = (api_key or get_quake_api_key() or "").strip()
        self.base_url = (base_url or cfg.quake_base_url).rstrip("/")
        self._client = httpx.Client(
            headers={
                "X-QuakeToken": self.api_key,
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    def _require_key(self) -> None:
        if not self.api_key:
            raise ValueError(
                "未配置 Quake API Token。请在「系统设置 → 测绘凭据」填写 Quake API Key。"
            )

    def search(
        self,
        query: str,
        *,
        start: int = 0,
        size: int = 20,
        latest: bool = True,
        include: list[str] | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> dict[str, Any]:
        self._require_key()
        from agent.tools.quake_query_defaults import apply_quake_query_defaults
        from agent.tools.quake_query_guard import validate_quake_query

        defaults = apply_quake_query_defaults(
            {
                "query": query,
                "start": start,
                "size": size,
                "start_time": start_time,
                "end_time": end_time,
            }
        )
        query = str(defaults["query"])
        validate_quake_query(query)
        payload: dict[str, Any] = {
            "query": query,
            "start": max(0, int(defaults.get("start") or 0)),
            "size": min(max(1, int(defaults.get("size") or 20)), 50),
            "latest": latest,
            "start_time": defaults["start_time"],
            "end_time": defaults["end_time"],
        }
        if include:
            payload["include"] = include
        resp = self._client.post(
            f"{self.base_url}/search/quake_service", json=payload
        )
        resp.raise_for_status()
        result = resp.json()
        if result.get("code") != 0:
            from agent.tools.quake_errors import format_quake_api_error

            raise RuntimeError(
                format_quake_api_error(result.get("code"), result.get("message"))
            )
        return result

    def get_user_info(self) -> dict[str, Any]:
        self._require_key()
        resp = self._client.get(f"{self.base_url}/user/info")
        resp.raise_for_status()
        result = resp.json()
        if result.get("code") != 0:
            from agent.tools.quake_errors import format_quake_api_error

            raise RuntimeError(format_quake_api_error(result.get("code"), result.get("message")))
        return result.get("data", {})

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> QuakeClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def compact_asset(item: dict[str, Any]) -> dict[str, Any]:
    """提取资产关键字段，减少 token 消耗（兼容 Quake v3 嵌套 service 结构）。"""
    service = item.get("service") if isinstance(item.get("service"), dict) else {}
    http = service.get("http") if isinstance(service.get("http"), dict) else {}
    components = item.get("components") if isinstance(item.get("components"), list) else []
    first_comp = components[0] if components and isinstance(components[0], dict) else {}

    location = item.get("location") if isinstance(item.get("location"), dict) else {}

    app_name = first_comp.get("product_name_en") or first_comp.get("product_name_cn") or ""
    service_name = service.get("name") or item.get("service")
    if isinstance(service_name, dict):
        service_name = service_name.get("name")

    return {
        "ip": item.get("ip"),
        "port": item.get("port"),
        "domain": item.get("domain"),
        "host": http.get("host") or item.get("hostname") or item.get("host"),
        "title": (http.get("title") or item.get("title") or "").strip(),
        "service": service_name,
        "app": app_name or item.get("app"),
        "app_version": first_comp.get("version") or item.get("app_version"),
        "status_code": http.get("status_code") or item.get("status_code"),
        "country": location.get("country_cn") or item.get("country"),
        "province": location.get("province_cn") or item.get("province"),
        "owner": item.get("owner") or item.get("org"),
        "transport": item.get("transport"),
        "honeypot": item.get("honeypot"),
    }
