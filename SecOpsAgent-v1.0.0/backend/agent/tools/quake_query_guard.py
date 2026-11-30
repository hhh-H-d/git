"""Quake DSL 查询校验：拦截高级会员语法，并限制授权探测域名。"""

from __future__ import annotations

import re

# 当前账号不可用、会触发 u3025 的 DSL 字段（组织/备案/正文/页面语义等）
PREMIUM_DSL_FIELDS: frozenset[str] = frozenset(
    {
        "owner",
        "icp_keywords",
        "icp",
        "icp_main",
        "icp_unit",
        "icp_license",
        "org",
        "company",
        "vendor",
        "product",
        "product_name",
        "product_name_cn",
        "product_name_en",
        "response",
        "body",
        "headers",
        "header",
        "title",
        "server",
        "page_type",
        "favicon",
        "icon",
        "banner",
        "html_hash",
        "body_hash",
        "favicon_hash",
        "email",
        "tel",
        "cert_subject",
        "cert_issuer",
        "cert_sn",
        "jarm",
        "tls",
        "ssl",
    }
)

# 推荐使用的常规字段
ALLOWED_DSL_FIELDS: tuple[str, ...] = (
    "domain",
    "ip",
    "port",
    "ports",
    "service",
    "services",
    "cert",
    "transport",
    "country",
    "country_cn",
    "province_cn",
    "city_cn",
    "isp",
    "asn",
    "is_latest",
    "honeypot",
    "app",
    "app_version",
    "hostname",
)

# 资产探测仅允许该主域及其子域（硬限制）
AUTHORIZED_RECON_ROOT_DOMAINS: tuple[str, ...] = ("sctbc.net",)

_SCOPE_FIELDS = ("domain", "cert", "hostname")

_FIELD_PATTERN = re.compile(
    r"(?:^|[\s(!])(" + "|".join(re.escape(f) for f in sorted(PREMIUM_DSL_FIELDS)) + r")\s*:",
    re.IGNORECASE,
)

# domain:"x" / domain:*.x / domain:x / cert:"x"
_SCOPE_VALUE_PATTERN = re.compile(
    r"(?:^|[\s(!])(?P<field>domain|cert|hostname)\s*:\s*"
    r"(?P<wild>\*\.)?"
    r"(?:\"(?P<q>[^\"]+)\"|(?P<u>[^\s&|()]+))",
    re.IGNORECASE,
)


class QuakePremiumQueryError(ValueError):
    """查询包含被禁止的高级会员 DSL 字段。"""


class QuakeScopeError(ValueError):
    """查询超出授权探测域名范围。"""


def detect_premium_fields(query: str) -> list[str]:
    if not (query or "").strip():
        return []
    found: list[str] = []
    for match in _FIELD_PATTERN.finditer(query):
        field = match.group(1).lower()
        if field not in found:
            found.append(field)
    return found


def allowed_fields_hint() -> str:
    return "、".join(ALLOWED_DSL_FIELDS)


def authorized_roots_hint() -> str:
    return "、".join(AUTHORIZED_RECON_ROOT_DOMAINS)


def _normalize_host(value: str) -> str:
    v = (value or "").strip().lower().rstrip(".")
    if v.startswith("*."):
        v = v[2:]
    return v


def _is_under_authorized_root(host: str) -> bool:
    host = _normalize_host(host)
    if not host:
        return False
    for root in AUTHORIZED_RECON_ROOT_DOMAINS:
        if host == root or host.endswith("." + root):
            return True
    return False


def extract_scope_hosts(query: str) -> list[str]:
    """提取 query 中 domain/cert/hostname 的主机名取值。"""
    hosts: list[str] = []
    for match in _SCOPE_VALUE_PATTERN.finditer(query or ""):
        raw = match.group("q") or match.group("u") or ""
        host = _normalize_host(raw)
        if host and host not in hosts:
            hosts.append(host)
    return hosts


def validate_recon_scope(query: str) -> None:
    """强制 Quake 探测落在授权主域（当前仅 sctbc.net）下。"""
    q = (query or "").strip()
    if not q:
        raise QuakeScopeError(
            f"查询不能为空。资产探测仅允许域名：{authorized_roots_hint()}。"
            f"示例: domain:\"sctbc.net\""
        )

    hosts = extract_scope_hosts(q)
    if not hosts:
        raise QuakeScopeError(
            "资产探测必须通过 domain/cert/hostname 限定在授权域名下，"
            f"当前仅允许：{authorized_roots_hint()}。"
            f"示例: domain:\"sctbc.net\"、domain:*.sctbc.net、"
            f"domain:\"sctbc.net\" AND service:\"http\"。"
            "禁止仅用 ip/port 等条件做无域名范围探测。"
        )

    outside = [h for h in hosts if not _is_under_authorized_root(h)]
    if outside:
        bad = ", ".join(outside)
        raise QuakeScopeError(
            f"超出授权探测范围: {bad}。"
            f"仅允许 {authorized_roots_hint()} 及其子域"
            f"（如 www.sctbc.net、*.sctbc.net）。"
            f"禁止探测 sctbc.edu.cn 或其他域名。"
        )


def validate_quake_query(query: str) -> None:
    """校验高级字段 + 授权域名范围。"""
    blocked = detect_premium_fields(query)
    if blocked:
        fields = ", ".join(blocked)
        raise QuakePremiumQueryError(
            f"禁止使用高级会员 DSL 字段: {fields}。"
            f"请仅使用: {allowed_fields_hint()}。"
            f"示例: domain:\"sctbc.net\"、domain:\"sctbc.net\" AND service:\"http\""
        )
    validate_recon_scope(query)
