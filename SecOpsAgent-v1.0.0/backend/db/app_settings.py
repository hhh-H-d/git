"""应用级配置（fscan、路径、Quake HTTP 等）持久化到 system_settings。"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any

from db.database import session_scope
from db.models import SystemSetting

APP_SETTINGS_KEY = "app"


@dataclass
class AppRuntimeConfig:
    fscan_path: str = "bin/fscan"
    fscan_timeout: int = 600
    quake_base_url: str = "https://quake.360.net/api/v3"
    default_workspace: str = ""
    data_dir: str = ""
    database_url: str = ""


def _read_blob_via_sqlite() -> dict[str, Any]:
    """在未初始化 SQLAlchemy 引擎时直接读 SQLite（避免 get_database_url 循环）。"""
    from db.paths import DEFAULT_DB_PATH, ensure_data_dirs

    ensure_data_dirs()
    if not DEFAULT_DB_PATH.is_file():
        return {}
    import sqlite3

    try:
        conn = sqlite3.connect(str(DEFAULT_DB_PATH))
        row = conn.execute(
            "SELECT value FROM system_settings WHERE key = ?",
            (APP_SETTINGS_KEY,),
        ).fetchone()
        conn.close()
    except sqlite3.Error:
        return {}
    if not row or not row[0]:
        return {}
    try:
        data = json.loads(row[0])
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _load_blob() -> dict[str, Any]:
    try:
        with session_scope() as session:
            row = session.get(SystemSetting, APP_SETTINGS_KEY)
            if row is None or not (row.value or "").strip():
                return {}
            try:
                data = json.loads(row.value)
            except json.JSONDecodeError:
                return {}
            return data if isinstance(data, dict) else {}
    except Exception:
        return _read_blob_via_sqlite()


def _save_blob(blob: dict[str, Any]) -> None:
    payload = json.dumps(blob, ensure_ascii=False)
    with session_scope() as session:
        row = session.get(SystemSetting, APP_SETTINGS_KEY)
        if row is None:
            session.add(SystemSetting(key=APP_SETTINGS_KEY, value=payload))
        else:
            row.value = payload


def get_app_config() -> AppRuntimeConfig:
    blob = _load_blob()
    cfg = AppRuntimeConfig()

    path = blob.get("fscan_path") or blob.get("afrog_path")
    if isinstance(path, str) and path.strip():
        # 旧默认 bin/afrog → 新默认 bin/fscan
        cleaned = path.strip()
        if cleaned.replace("\\", "/") in {"bin/afrog", "bin/afrog.exe"}:
            cleaned = "bin/fscan"
        cfg.fscan_path = cleaned

    timeout = blob.get("fscan_timeout", blob.get("afrog_timeout"))
    if timeout is not None:
        try:
            cfg.fscan_timeout = int(timeout)
        except (TypeError, ValueError):
            pass

    if isinstance(blob.get("quake_base_url"), str) and blob["quake_base_url"].strip():
        cfg.quake_base_url = blob["quake_base_url"].strip().rstrip("/")
    if isinstance(blob.get("default_workspace"), str):
        cfg.default_workspace = blob["default_workspace"].strip()
    if isinstance(blob.get("data_dir"), str):
        cfg.data_dir = blob["data_dir"].strip()
    if isinstance(blob.get("database_url"), str):
        cfg.database_url = blob["database_url"].strip()
    return cfg


def save_app_config(
    *,
    fscan_path: str | None = None,
    fscan_timeout: int | None = None,
    quake_base_url: str | None = None,
    default_workspace: str | None = None,
    data_dir: str | None = None,
    database_url: str | None = None,
    # 兼容旧参数名
    afrog_path: str | None = None,
    afrog_timeout: int | None = None,
) -> AppRuntimeConfig:
    blob = _load_blob()
    current = get_app_config()

    path = fscan_path if fscan_path is not None else afrog_path
    if path is not None:
        blob["fscan_path"] = path.strip() or current.fscan_path
    timeout = fscan_timeout if fscan_timeout is not None else afrog_timeout
    if timeout is not None:
        blob["fscan_timeout"] = int(timeout)
    if quake_base_url is not None:
        blob["quake_base_url"] = quake_base_url.strip().rstrip("/") or current.quake_base_url
    if default_workspace is not None:
        blob["default_workspace"] = default_workspace.strip()
    if data_dir is not None:
        blob["data_dir"] = data_dir.strip()
    if database_url is not None:
        blob["database_url"] = database_url.strip()

    blob.pop("quake_mcp_command", None)
    blob.pop("quake_mcp_args", None)
    blob.pop("afrog_path", None)
    blob.pop("afrog_timeout", None)

    _save_blob(blob)
    from agent.config import get_settings

    get_settings.cache_clear()
    return get_app_config()


def as_dict(cfg: AppRuntimeConfig | None = None) -> dict[str, Any]:
    return asdict(cfg or get_app_config())
