"""一次性将项目根 .env 迁入 SQLite，随后删除 .env 文件。"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from db.paths import PROJECT_ROOT

logger = logging.getLogger(__name__)

_PLACEHOLDER_QUAKE_KEYS = frozenset({"", "your-quake-api-key", "your_quake_api_key"})


def _env_file_path() -> Path:
    return PROJECT_ROOT / ".env"


def _load_env_file() -> dict[str, str | None]:
    path = _env_file_path()
    if not path.is_file():
        return {}
    raw = dotenv_values(path)
    return {k: (v.strip() if isinstance(v, str) else v) for k, v in raw.items() if k}


def migrate_env_to_database() -> bool:
    """若存在 .env，将 LLM / 应用 / 测绘凭据写入数据库并删除 .env。"""
    env = _load_env_file()
    if not env:
        return False

    migrated = False

    # LLM
    llm_key = (env.get("OPENAI_API_KEY") or "").strip()
    llm_url = (env.get("OPENAI_BASE_URL") or "").strip()
    llm_model = (env.get("LLM_MODEL") or "").strip()
    llm_temp = env.get("OPENAI_TEMPERATURE")

    from llm.runtime_config import _load_db_blob, save_llm_config

    if _load_db_blob() is None and (llm_key or llm_url or llm_model):
        temp_val = None
        if llm_temp is not None and str(llm_temp).strip():
            try:
                temp_val = float(llm_temp)
            except ValueError:
                temp_val = None
        save_llm_config(
            openai_api_key=llm_key or None,
            openai_base_url=llm_url or None,
            llm_model=llm_model or None,
            openai_temperature=temp_val,
        )
        migrated = True
        logger.info("已从 .env 迁移 LLM 配置到数据库")

    # 应用级
    from db.app_settings import _load_blob as _load_app_blob, save_app_config

    app_blob = _load_app_blob()
    app_updates: dict[str, Any] = {}
    if not app_blob.get("fscan_path") and not app_blob.get("afrog_path"):
        if env.get("FSCAN_PATH"):
            app_updates["fscan_path"] = env["FSCAN_PATH"]
        elif env.get("AFROG_PATH"):
            # 历史变量名，迁入后按 fscan 路径理解；若仍是 bin/afrog 则改默认
            legacy = env["AFROG_PATH"]
            app_updates["fscan_path"] = "bin/fscan" if "afrog" in legacy.lower() else legacy
    if not app_blob.get("fscan_timeout") and not app_blob.get("afrog_timeout"):
        raw_timeout = env.get("FSCAN_TIMEOUT") or env.get("AFROG_TIMEOUT")
        if raw_timeout:
            try:
                app_updates["fscan_timeout"] = int(raw_timeout)
            except ValueError:
                pass
    if not app_blob.get("quake_base_url") and env.get("QUAKE_BASE_URL"):
        app_updates["quake_base_url"] = env["QUAKE_BASE_URL"]
    if not app_blob.get("database_url") and env.get("DATABASE_URL"):
        app_updates["database_url"] = env["DATABASE_URL"]
    if not app_blob.get("data_dir") and env.get("SECOPS_DATA_DIR"):
        app_updates["data_dir"] = env["SECOPS_DATA_DIR"]
    if not app_blob.get("default_workspace") and env.get("SECOPS_WORKSPACE"):
        app_updates["default_workspace"] = env["SECOPS_WORKSPACE"]

    if app_updates:
        save_app_config(**app_updates)
        migrated = True
        logger.info("已从 .env 迁移应用配置到数据库")

    # Quake / Hunter / FOFA → 测绘凭据库（不再写入 MCP）
    quake_key = (env.get("QUAKE_API_KEY") or "").strip()
    hunter_key = (env.get("HUNTER_API_KEY") or "").strip()
    fofa_email = (env.get("FOFA_EMAIL") or "").strip()
    fofa_key = (env.get("FOFA_API_KEY") or "").strip()
    if any([quake_key, hunter_key, fofa_email, fofa_key]):
        from db.credentials import get_credentials, save_credentials

        existing = get_credentials()
        save_kwargs: dict = {}
        if quake_key and quake_key.lower() not in _PLACEHOLDER_QUAKE_KEYS and not existing.quake_api_key:
            save_kwargs["quake_api_key"] = quake_key
        if hunter_key and not existing.hunter_api_key:
            save_kwargs["hunter_api_key"] = hunter_key
        if fofa_email and not existing.fofa_email:
            save_kwargs["fofa_email"] = fofa_email
        if fofa_key and not existing.fofa_api_key:
            save_kwargs["fofa_api_key"] = fofa_key
        if save_kwargs:
            save_credentials(**save_kwargs)
            migrated = True
            logger.info("已从 .env 迁移测绘凭据到数据库")

    path = _env_file_path()
    try:
        os.remove(path)
        logger.info("已删除 %s（配置已迁入 SQLite）", path)
    except OSError as exc:
        logger.warning("无法删除 .env: %s", exc)

    return migrated
