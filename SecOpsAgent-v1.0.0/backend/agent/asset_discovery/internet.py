"""互联网资产测绘。

平台：Hunter / FOFA / Quake。结果按 IP 聚合为统一主机结构。
本项目强制仅测绘授权域名 sctbc.net。
"""

from __future__ import annotations

import base64
import logging
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

logger = logging.getLogger(__name__)

AUTHORIZED_DOMAIN = "sctbc.net"
_INTERNET_SOURCES = frozenset({"hunter", "fofa", "quake"})


@dataclass
class AssetRecord:
    ip: str
    hostname: str = ""
    port: int = 0
    protocol: str = "tcp"
    service: str = ""
    product: str = ""
    title: str = ""


@dataclass
class DiscoveredHost:
    address: str
    hostname: str = ""
    state: str = "up"
    title: str = ""
    ports: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ip": self.address,
            "hostname": self.hostname,
            "state": self.state,
            "title": self.title,
            "ports": self.ports,
        }


@dataclass
class _HostAccumulator:
    address: str
    hostname: str = ""
    ports: dict[tuple[int, str], dict[str, Any]] = field(default_factory=dict)
    titles: set[str] = field(default_factory=set)

    def add(self, record: AssetRecord) -> None:
        if record.hostname and not self.hostname:
            self.hostname = record.hostname
        if record.port > 0:
            key = (record.port, record.protocol or "tcp")
            if key not in self.ports:
                self.ports[key] = {
                    "port": record.port,
                    "protocol": record.protocol or "tcp",
                    "state": "open",
                    "service": record.service or record.protocol,
                    "product": record.product,
                }
        if record.title:
            self.titles.add(record.title)

    def to_host(self) -> DiscoveredHost:
        title = next(iter(self.titles), "")[:128] if self.titles else ""
        return DiscoveredHost(
            address=self.address,
            hostname=self.hostname,
            title=title,
            ports=sorted(self.ports.values(), key=lambda p: int(p["port"])),
        )


def normalize_authorized_domain(domain: str | None = None) -> str:
    """校验并归一化域名；仅允许 sctbc.net 及其子域，默认 sctbc.net。"""
    raw = (domain or AUTHORIZED_DOMAIN).strip().lower().rstrip(".")
    if raw.startswith("*."):
        raw = raw[2:]
    if not raw:
        return AUTHORIZED_DOMAIN
    if raw == AUTHORIZED_DOMAIN or raw.endswith("." + AUTHORIZED_DOMAIN):
        # 测绘查询统一用根域（Hunter suffix / FOFA domain / Quake domain）
        return AUTHORIZED_DOMAIN
    raise ValueError(
        f"超出授权测绘范围: {domain!r}。仅允许 {AUTHORIZED_DOMAIN} 及其子域。"
    )


def _quake_api_key() -> str:
    try:
        from db.credentials import resolve_quake_api_key

        key = resolve_quake_api_key()
        if key:
            return key
    except Exception:  # noqa: BLE001
        pass
    raise ValueError("未配置 Quake API Key。请到「系统设置 → 测绘凭据」填写。")


def _hunter_api_key() -> str:
    try:
        from db.credentials import resolve_hunter_api_key

        key = resolve_hunter_api_key()
        if key:
            return key
    except Exception:  # noqa: BLE001
        pass
    raise ValueError("未配置 Hunter API Key。请到「系统设置 → 测绘凭据」填写。")


def _fofa_email_and_key() -> tuple[str, str]:
    try:
        from db.credentials import resolve_fofa_credentials

        email, key = resolve_fofa_credentials()
    except Exception as exc:  # noqa: BLE001
        raise ValueError("读取 FOFA 凭据失败。请到「系统设置 → 测绘凭据」填写。") from exc
    if not email:
        raise ValueError("未配置 FOFA 邮箱。请到「系统设置 → 测绘凭据」填写。")
    if not key:
        raise ValueError("未配置 FOFA API Key。请到「系统设置 → 测绘凭据」填写。")
    return email, key


def _group_records(records: list[AssetRecord]) -> list[DiscoveredHost]:
    buckets: dict[str, _HostAccumulator] = {}
    for record in records:
        ip = record.ip.strip()
        if not ip:
            continue
        bucket = buckets.setdefault(ip, _HostAccumulator(address=ip))
        bucket.add(record)
    return [bucket.to_host() for bucket in buckets.values()]


def _hunter_query(domain: str) -> str:
    return f'domain.suffix="{domain}"'


def _fofa_query(domain: str) -> str:
    return f'domain="{domain}"'


def _quake_query(domain: str) -> str:
    return f'domain:"{domain}"'


def _fetch_hunter(
    domain: str,
    *,
    max_pages: int,
    page_size: int,
    delay: float,
) -> list[AssetRecord]:
    api_key = _hunter_api_key()
    query = _hunter_query(domain)
    encoded = base64.urlsafe_b64encode(query.encode("utf-8")).decode("ascii")
    records: list[AssetRecord] = []

    with httpx.Client(timeout=60.0) as client:
        for page in range(1, max_pages + 1):
            resp = client.get(
                "https://hunter.qianxin.com/openApi/search",
                params={
                    "api-key": api_key,
                    "search": encoded,
                    "page": page,
                    "page_size": page_size,
                    "is_web": 3,
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            code = payload.get("code")
            if code not in (200, "200"):
                message = payload.get("message") or payload.get("msg") or "Hunter API 错误"
                raise ValueError(f"Hunter 查询失败: {message}")

            data = payload.get("data") or {}
            items = data.get("arr") or data.get("list") or []
            if not items:
                break

            for item in items:
                ip = str(item.get("ip") or "").strip()
                if not ip:
                    continue
                port_raw = item.get("port")
                try:
                    port = int(port_raw) if port_raw is not None else 0
                except (TypeError, ValueError):
                    port = 0
                records.append(
                    AssetRecord(
                        ip=ip,
                        hostname=str(item.get("domain") or item.get("url") or "").strip(),
                        port=port,
                        protocol=str(item.get("protocol") or "tcp").strip() or "tcp",
                        service=str(item.get("protocol") or "").strip(),
                        title=str(item.get("web_title") or item.get("title") or "").strip(),
                    )
                )

            if page < max_pages and delay > 0:
                time.sleep(delay)

    return records


def _fetch_fofa(
    domain: str,
    *,
    max_pages: int,
    page_size: int,
    delay: float,
) -> list[AssetRecord]:
    email, api_key = _fofa_email_and_key()
    query = _fofa_query(domain)
    encoded = base64.b64encode(query.encode("utf-8")).decode("ascii")
    records: list[AssetRecord] = []
    safe_size = min(max(page_size, 1), 100)

    with httpx.Client(timeout=60.0) as client:
        for page in range(1, max_pages + 1):
            resp = client.get(
                "https://fofa.info/api/v1/search/all",
                params={
                    "email": email,
                    "key": api_key,
                    "qbase64": encoded,
                    "page": page,
                    "size": safe_size,
                    "fields": "ip,port,host,domain,title,protocol,server",
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("error") and payload.get("errmsg"):
                raise ValueError(f"FOFA 查询失败: {payload['errmsg']}")

            rows = payload.get("results") or []
            if not rows:
                break

            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) < 2:
                    continue
                ip = str(row[0] or "").strip()
                if not ip:
                    continue
                try:
                    port = int(row[1]) if row[1] is not None else 0
                except (TypeError, ValueError):
                    port = 0
                hostname = ""
                if len(row) > 2 and row[2]:
                    hostname = str(row[2]).strip()
                elif len(row) > 3 and row[3]:
                    hostname = str(row[3]).strip()
                title = str(row[4]).strip() if len(row) > 4 and row[4] else ""
                protocol = str(row[5]).strip() if len(row) > 5 and row[5] else "tcp"
                server = str(row[6]).strip() if len(row) > 6 and row[6] else ""
                records.append(
                    AssetRecord(
                        ip=ip,
                        hostname=hostname,
                        port=port,
                        protocol=protocol or "tcp",
                        service=protocol or server,
                        product=server,
                        title=title,
                    )
                )

            if page < max_pages and delay > 0:
                time.sleep(delay)

    return records


def _fetch_quake(
    domain: str,
    *,
    max_pages: int,
    page_size: int,
    delay: float,
) -> list[AssetRecord]:
    """Quake HTTP 直查：仅 query/start/size，不传 include / 时间窗。"""
    api_key = _quake_api_key()
    from agent.tools.quake_errors import format_quake_api_error

    query = _quake_query(domain)
    records: list[AssetRecord] = []
    safe_size = min(max(page_size, 1), 100)

    with httpx.Client(timeout=60.0) as client:
        start = 0
        for page in range(1, max_pages + 1):
            resp = client.post(
                "https://quake.360.net/api/v3/search/quake_service",
                headers={"X-QuakeToken": api_key, "Content-Type": "application/json"},
                json={
                    "query": query,
                    "start": start,
                    "size": safe_size,
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("code") not in (0, "0", None):
                raise ValueError(
                    format_quake_api_error(payload.get("code"), payload.get("message"))
                )

            items = payload.get("data") or []
            if not items:
                break

            for item in items:
                if not isinstance(item, dict):
                    continue
                ip = str(item.get("ip") or "").strip()
                if not ip:
                    continue
                try:
                    port = int(item.get("port") or 0)
                except (TypeError, ValueError):
                    port = 0
                service = item.get("service") or {}
                if isinstance(service, dict):
                    http = service.get("http") if isinstance(service.get("http"), dict) else {}
                    protocol = str(
                        service.get("name")
                        or (http.get("version") if isinstance(http, dict) else None)
                        or "tcp"
                    )
                    title = str((http.get("title") if isinstance(http, dict) else None) or item.get("title") or "").strip()
                else:
                    protocol = "tcp"
                    title = str(item.get("title") or "").strip()
                hostname = str(item.get("domain") or item.get("hostname") or "").strip()
                records.append(
                    AssetRecord(
                        ip=ip,
                        hostname=hostname,
                        port=port,
                        protocol=protocol or "tcp",
                        service=protocol or "tcp",
                        title=title,
                    )
                )

            start += len(items)
            if page < max_pages and delay > 0:
                time.sleep(delay)

    return records


def run_internet_discovery(
    domain: str | None = None,
    source: str = "quake",
    *,
    max_pages: int = 2,
    page_size: int = 50,
    delay: float = 1.0,
) -> list[DiscoveredHost]:
    """通过网络空间测绘平台发现授权域名关联的互联网资产。"""
    root = normalize_authorized_domain(domain)
    normalized_source = (source or "quake").strip().lower()
    if normalized_source not in _INTERNET_SOURCES:
        raise ValueError(f"暂不支持的互联网发现平台: {source}（可选 hunter/fofa/quake）")

    safe_pages = min(max(int(max_pages), 1), 5)
    safe_size = min(max(int(page_size), 1), 100)
    safe_delay = max(float(delay), 0.0)

    fetchers = {
        "hunter": _fetch_hunter,
        "fofa": _fetch_fofa,
        "quake": _fetch_quake,
    }
    records = fetchers[normalized_source](
        root,
        max_pages=safe_pages,
        page_size=safe_size,
        delay=safe_delay,
    )
    hosts = _group_records(records)
    logger.info(
        "互联网资产发现完成 domain=%s source=%s records=%s hosts=%s",
        root,
        normalized_source,
        len(records),
        len(hosts),
    )
    return hosts
