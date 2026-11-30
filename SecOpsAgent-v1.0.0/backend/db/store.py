"""本地产物存储：文件写磁盘，元数据进 SQLite。"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

from db.database import session_scope
from db.models import Artifact, OpsEvent, OpsJob, utcnow
from db.paths import ARTIFACTS_DIR, ensure_data_dirs


def new_id(n: int = 16) -> str:
    return uuid.uuid4().hex[:n]


def _job_dir(job_id: str, created_at: datetime | None = None) -> Path:
    ensure_data_dirs()
    day = (created_at or utcnow()).strftime("%Y%m%d")
    path = ARTIFACTS_DIR / day / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def storage_key_for(job_id: str, filename: str, created_at: datetime | None = None) -> str:
    day = (created_at or utcnow()).strftime("%Y%m%d")
    return f"{day}/{job_id}/{filename}"


def resolve_artifact_path(storage_key: str) -> Path:
    target = (ARTIFACTS_DIR / storage_key).resolve()
    root = ARTIFACTS_DIR.resolve()
    if not str(target).startswith(str(root)):
        raise ValueError("非法 storage_key")
    return target


def write_bytes(storage_key: str, data: bytes) -> Path:
    path = resolve_artifact_path(storage_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def write_text(storage_key: str, text: str) -> Path:
    return write_bytes(storage_key, text.encode("utf-8"))


def create_job(
    *,
    agent_id: str,
    label: str,
    request: str,
    workspace: str,
) -> OpsJob:
    job_id = new_id(16)
    with session_scope() as session:
        job = OpsJob(
            id=job_id,
            agent_id=agent_id,
            label=label,
            request=request,
            workspace=workspace,
            status="running",
        )
        session.add(job)
        session.flush()
        # 预创建目录
        _job_dir(job_id, job.created_at)
        session.expunge(job)
        return job


def append_event(
    job_id: str,
    *,
    kind: str,
    message: str = "",
    stage: str | None = None,
    payload: dict[str, Any] | None = None,
) -> None:
    with session_scope() as session:
        session.add(
            OpsEvent(
                job_id=job_id,
                kind=kind,
                message=message or "",
                stage=stage,
                payload_json=json.dumps(payload or {}, ensure_ascii=False, default=str),
            )
        )


def register_artifact(
    *,
    job_id: str,
    name: str,
    storage_key: str,
    type_: str = "file",
    mime_type: str = "application/octet-stream",
    size_bytes: int = 0,
) -> Artifact:
    artifact_id = new_id(16)
    with session_scope() as session:
        art = Artifact(
            id=artifact_id,
            job_id=job_id,
            name=name,
            type=type_,
            mime_type=mime_type,
            storage_key=storage_key,
            size_bytes=size_bytes,
        )
        session.add(art)
        session.flush()
        session.expunge(art)
        return art


def persist_job_outputs(
    job_id: str,
    *,
    report: str,
    findings: dict[str, Any],
    summary: dict[str, Any],
    scope_summary: dict[str, Any],
    evidence_summary: dict[str, Any],
    succeeded: bool,
    error: str | None = None,
) -> dict[str, str]:
    """把报告/发现/摘要写入本地文件夹，并更新 SQLite。"""
    report_key = storage_key_for(job_id, "report.md")
    findings_key = storage_key_for(job_id, "findings.json")
    summary_key = storage_key_for(job_id, "summary.json")

    report_path = write_text(report_key, report or "")
    findings_path = write_text(
        findings_key, json.dumps(findings, ensure_ascii=False, indent=2)
    )
    summary_path = write_text(
        summary_key, json.dumps(summary, ensure_ascii=False, indent=2)
    )

    register_artifact(
        job_id=job_id,
        name="report.md",
        storage_key=report_key,
        type_="report",
        mime_type="text/markdown",
        size_bytes=report_path.stat().st_size,
    )
    register_artifact(
        job_id=job_id,
        name="findings.json",
        storage_key=findings_key,
        type_="findings",
        mime_type="application/json",
        size_bytes=findings_path.stat().st_size,
    )
    register_artifact(
        job_id=job_id,
        name="summary.json",
        storage_key=summary_key,
        type_="summary",
        mime_type="application/json",
        size_bytes=summary_path.stat().st_size,
    )

    with session_scope() as session:
        job = session.get(OpsJob, job_id)
        if job is None:
            raise ValueError(f"job not found: {job_id}")
        job.status = "completed" if succeeded else "failed"
        job.report_path = report_key
        job.findings_path = findings_key
        job.summary_path = summary_key
        job.summary_json = json.dumps(summary, ensure_ascii=False, default=str)
        job.scope_json = json.dumps(scope_summary, ensure_ascii=False, default=str)
        job.evidence_json = json.dumps(evidence_summary, ensure_ascii=False, default=str)
        job.error = error
        job.finished_at = utcnow()

    return {
        "report": report_key,
        "findings": findings_key,
        "summary": summary_key,
        "report_abs": str(report_path),
        "findings_abs": str(findings_path),
        "summary_abs": str(summary_path),
    }


def mark_job_failed(job_id: str, error: str) -> None:
    with session_scope() as session:
        job = session.get(OpsJob, job_id)
        if job is None:
            return
        job.status = "failed"
        job.error = error
        job.finished_at = utcnow()


def list_jobs(limit: int = 50) -> list[OpsJob]:
    with session_scope() as session:
        rows = session.scalars(
            select(OpsJob).order_by(OpsJob.created_at.desc()).limit(limit)
        ).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def get_job(job_id: str) -> OpsJob | None:
    with session_scope() as session:
        job = session.get(OpsJob, job_id)
        if job is None:
            return None
        session.expunge(job)
        return job


def list_job_events(job_id: str, limit: int = 500) -> list[OpsEvent]:
    with session_scope() as session:
        rows = session.scalars(
            select(OpsEvent)
            .where(OpsEvent.job_id == job_id)
            .order_by(OpsEvent.id.asc())
            .limit(limit)
        ).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def list_job_artifacts(job_id: str) -> list[Artifact]:
    with session_scope() as session:
        rows = session.scalars(
            select(Artifact)
            .where(Artifact.job_id == job_id)
            .order_by(Artifact.created_at.asc())
        ).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def get_artifact(artifact_id: str) -> Artifact | None:
    with session_scope() as session:
        art = session.get(Artifact, artifact_id)
        if art is None:
            return None
        session.expunge(art)
        return art
