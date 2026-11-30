"""Quake API Key：仅从系统设置测绘凭据读取。"""

from __future__ import annotations


def get_quake_api_key() -> str:
    try:
        from db.credentials import resolve_quake_api_key

        return resolve_quake_api_key()
    except Exception:  # noqa: BLE001
        return ""


def quake_api_key_configured() -> bool:
    return bool(get_quake_api_key())
