"""SQLite 与本地产物持久化测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from db.database import init_db
from db.paths import ARTIFACTS_DIR, ensure_data_dirs
from db import store as db_store


def test_sqlite_job_and_artifacts(tmp_path, monkeypatch):
    # 将数据目录指向临时路径
    import db.paths as paths
    import db.store as store_mod

    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)
    monkeypatch.setattr(paths, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(paths, "DEFAULT_DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(store_mod, "ARTIFACTS_DIR", tmp_path / "artifacts")

    # 重置引擎
    import db.database as database

    database._engine = None
    database._SessionLocal = None
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")

    ensure_data_dirs()
    init_db()

    job = db_store.create_job(
        agent_id="网络安全运营经理",
        label="t1",
        request="测试任务",
        workspace=str(tmp_path / "ws"),
    )
    db_store.append_event(job.id, kind="status", message="started", stage="ops")
    paths_out = db_store.persist_job_outputs(
        job.id,
        report="# 报告\n\n确认发现 0",
        findings={"findings": [], "excluded_findings": []},
        summary={"finding_count": 0, "excluded_count": 0},
        scope_summary={"total": 0},
        evidence_summary={"hypothesis_count": 0},
        succeeded=True,
    )

    assert paths_out["report"].endswith("report.md")
    report_file = store_mod.resolve_artifact_path(paths_out["report"])
    assert report_file.is_file()
    assert "报告" in report_file.read_text(encoding="utf-8")

    loaded = db_store.get_job(job.id)
    assert loaded is not None
    assert loaded.status == "completed"
    assert loaded.report_path == paths_out["report"]

    arts = db_store.list_job_artifacts(job.id)
    assert len(arts) == 3
    events = db_store.list_job_events(job.id)
    assert any(e.kind == "status" for e in events)
