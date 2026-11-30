"""测绘平台凭据（Quake / Hunter / FOFA）持久化到 system_settings。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from db.database import session_scope
from db.models import SystemSetting

CREDENTIALS_KEY = "credentials"
_PLACEHOLDERS = frozenset(
    {
        "",
        "your-quake-api-key",
        "your_quake_api_key",
        "your-hunter-api-key",
        "your-fofa-api-key",
    }
)


@dataclass
class DiscoveryCredentials:
    quake_api_key: str = ""
    hunter_api_key: str = ""
    fofa_email: str = ""
    fofa_api_key: str = ""


def _load_blob() -> dict[str, Any]:
    try:
        with session_scope() as session:
            row = session.get(SystemSetting, CREDENTIALS_KEY)
            if row is None or not (row.value or "").strip():
                return {}
            try:
                data = json.loads(row.value)
            except json.JSONDecodeError:
                return {}
            return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _save_blob(blob: dict[str, Any]) -> None:
    payload = json.dumps(blob, ensure_ascii=False)
    with session_scope() as session:
        row = session.get(SystemSetting, CREDENTIALS_KEY)
        if row is None:
            session.add(SystemSetting(key=CREDENTIALS_KEY, value=payload))
        else:
            row.value = payload


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _is_real(value: str) -> bool:
    return bool(value) and value.lower() not in _PLACEHOLDERS


def get_credentials() -> DiscoveryCredentials:
    blob = _load_blob()
    return DiscoveryCredentials(
        quake_api_key=_clean(blob.get("quake_api_key") if isinstance(blob.get("quake_api_key"), str) else ""),
        hunter_api_key=_clean(blob.get("hunter_api_key") if isinstance(blob.get("hunter_api_key"), str) else ""),
        fofa_email=_clean(blob.get("fofa_email") if isinstance(blob.get("fofa_email"), str) else ""),
        fofa_api_key=_clean(blob.get("fofa_api_key") if isinstance(blob.get("fofa_api_key"), str) else ""),
    )


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:3]}***{value[-3:]}"


def mask_email(value: str) -> str:
    """邮箱掩码：本地部分保留前缀，域名完整保留（如 143***@qq.com）。"""
    email = (value or "").strip()
    if not email:
        return ""
    if "@" not in email:
        return mask_secret(email)
    local, _, domain = email.partition("@")
    if not local:
        return f"***@{domain}"
    if len(local) == 1:
        masked_local = "*"
    elif len(local) <= 3:
        masked_local = local[0] + "***"
    else:
        masked_local = local[:3] + "***"
    return f"{masked_local}@{domain}"


def public_credentials(cfg: DiscoveryCredentials | None = None) -> dict[str, Any]:
    c = cfg or get_credentials()
    email_configured = bool(c.fofa_email)
    return {
        "quake_api_key_configured": _is_real(c.quake_api_key),
        "quake_api_key_masked": mask_secret(c.quake_api_key) if _is_real(c.quake_api_key) else "",
        "hunter_api_key_configured": _is_real(c.hunter_api_key),
        "hunter_api_key_masked": mask_secret(c.hunter_api_key) if _is_real(c.hunter_api_key) else "",
        "fofa_email_configured": email_configured,
        "fofa_email_masked": mask_email(c.fofa_email) if email_configured else "",
        "fofa_api_key_configured": _is_real(c.fofa_api_key),
        "fofa_api_key_masked": mask_secret(c.fofa_api_key) if _is_real(c.fofa_api_key) else "",
        "authorized_domain": "sctbc.net",
    }


def save_credentials(
    *,
    quake_api_key: str | None = None,
    hunter_api_key: str | None = None,
    fofa_email: str | None = None,
    fofa_api_key: str | None = None,
    clear_quake_api_key: bool = False,
    clear_hunter_api_key: bool = False,
    clear_fofa_email: bool = False,
    clear_fofa_api_key: bool = False,
) -> DiscoveryCredentials:
    blob = _load_blob()
    current = get_credentials()

    if clear_quake_api_key:
        blob["quake_api_key"] = ""
    elif quake_api_key is not None and quake_api_key.strip():
        blob["quake_api_key"] = quake_api_key.strip()
    else:
        blob["quake_api_key"] = current.quake_api_key

    if clear_hunter_api_key:
        blob["hunter_api_key"] = ""
    elif hunter_api_key is not None and hunter_api_key.strip():
        blob["hunter_api_key"] = hunter_api_key.strip()
    else:
        blob["hunter_api_key"] = current.hunter_api_key

    if clear_fofa_email:
        blob["fofa_email"] = ""
    elif fofa_email is not None and fofa_email.strip():
        blob["fofa_email"] = fofa_email.strip()
    else:
        blob["fofa_email"] = current.fofa_email

    if clear_fofa_api_key:
        blob["fofa_api_key"] = ""
    elif fofa_api_key is not None and fofa_api_key.strip():
        blob["fofa_api_key"] = fofa_api_key.strip()
    else:
        blob["fofa_api_key"] = current.fofa_api_key

    _save_blob(blob)
    return get_credentials()


def resolve_quake_api_key() -> str:
    """仅从系统设置凭据读取，不读环境变量 / MCP。"""
    cfg = get_credentials()
    return cfg.quake_api_key if _is_real(cfg.quake_api_key) else ""


def resolve_hunter_api_key() -> str:
    """仅从系统设置凭据读取，不读环境变量。"""
    cfg = get_credentials()
    return cfg.hunter_api_key if _is_real(cfg.hunter_api_key) else ""


def resolve_fofa_credentials() -> tuple[str, str]:
    """仅从系统设置凭据读取，不读环境变量。"""
    cfg = get_credentials()
    email = cfg.fofa_email
    key = cfg.fofa_api_key if _is_real(cfg.fofa_api_key) else ""
    return email, key
