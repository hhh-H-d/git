"""测绘凭据读写测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


def test_credentials_save_and_mask(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "creds.db"
    monkeypatch.setattr(
        "db.database.get_database_url",
        lambda: f"sqlite:///{db_path}",
    )

    import db.database as database

    database._engine = None
    database._SessionLocal = None

    from db.database import init_db
    from db.credentials import get_credentials, public_credentials, save_credentials

    init_db()

    empty = public_credentials()
    assert empty["quake_api_key_configured"] is False
    assert empty["hunter_api_key_configured"] is False
    assert empty["fofa_api_key_configured"] is False

    save_credentials(
        quake_api_key="quake-secret-key-001",
        hunter_api_key="hunter-secret-key-002",
        fofa_email="ops@example.com",
        fofa_api_key="fofa-secret-key-003",
    )
    cfg = get_credentials()
    assert cfg.quake_api_key == "quake-secret-key-001"
    assert cfg.hunter_api_key == "hunter-secret-key-002"
    assert cfg.fofa_email == "ops@example.com"

    pub = public_credentials(cfg)
    assert pub["quake_api_key_configured"] is True
    assert "***" in pub["quake_api_key_masked"]
    assert pub["fofa_email_configured"] is True
    assert pub["fofa_email_masked"] == "o***@example.com"
    assert "ops@example.com" not in str(pub)
    assert "quake-secret" not in str(pub)

    save_credentials(clear_quake_api_key=True)
    assert get_credentials().quake_api_key == ""
    assert get_credentials().hunter_api_key == "hunter-secret-key-002"


def test_credentials_api_roundtrip(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "creds-api.db"
    monkeypatch.setattr(
        "db.database.get_database_url",
        lambda: f"sqlite:///{db_path}",
    )

    import db.database as database

    database._engine = None
    database._SessionLocal = None

    from db.database import init_db
    from fastapi.testclient import TestClient
    from main import app

    init_db()
    client = TestClient(app)

    r = client.get("/api/settings/credentials")
    assert r.status_code == 200
    assert r.json()["authorized_domain"] == "sctbc.net"
    assert r.json()["quake_api_key_configured"] is False

    r = client.put(
        "/api/settings/credentials",
        json={
            "quake_api_key": "api-quake-key-xyz",
            "hunter_api_key": "api-hunter-key-xyz",
            "fofa_email": "a@b.com",
            "fofa_api_key": "api-fofa-key-xyz",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["quake_api_key_configured"] is True
    assert "***" in body["quake_api_key_masked"]
    assert body["fofa_email_configured"] is True
    assert body["fofa_email_masked"] == "*@b.com"
    assert "a@b.com" not in str(body)
    assert "api-quake-key" not in str(body)

    r = client.get("/api/settings/credentials")
    assert r.json()["hunter_api_key_configured"] is True
