"""LLM 系统设置持久化测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


def test_llm_settings_roundtrip(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "settings.db"
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)

    import db.database as database

    database._engine = None
    database._SessionLocal = None
    monkeypatch.setattr(database, "get_database_url", lambda: f"sqlite:///{db_path}")

    from agent.config import get_settings
    from db.database import init_db
    from llm.runtime_config import get_llm_config, public_llm_config, save_llm_config

    get_settings.cache_clear()
    init_db()

    cfg = get_llm_config()
    assert cfg.openai_api_key == ""
    assert cfg.llm_model == "deepseek-chat"
    assert not cfg.openai_api_key

    saved = save_llm_config(
        openai_api_key="db-key-abcdefgh",
        openai_base_url="https://api.deepseek.com/v1",
        llm_model="deepseek-chat",
        openai_temperature=0.1,
    )
    assert saved.source == "db"
    assert saved.openai_api_key == "db-key-abcdefgh"
    assert saved.openai_base_url == "https://api.deepseek.com/v1"
    assert saved.llm_model == "deepseek-chat"

    assert get_llm_config().openai_api_key == "db-key-abcdefgh"

    pub = public_llm_config()
    assert pub["api_key_configured"] is True
    assert "abcdefgh" not in pub["api_key_masked"] or len(pub["api_key_masked"]) < 20

    again = save_llm_config(llm_model="deepseek-reasoner", openai_api_key="")
    assert again.openai_api_key == "db-key-abcdefgh"
    assert again.llm_model == "deepseek-reasoner"

    cleared = save_llm_config(clear_api_key=True)
    assert cleared.openai_api_key == ""
    assert public_llm_config(cleared)["api_key_configured"] is False
    assert get_llm_config().openai_api_key == ""
