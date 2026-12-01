"""运营任务：SSE 流式执行 + SQLite/本地产物持久化。"""

from __future__ import annotations

import json
import os
import queue
import threading
from typing import Any, Iterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from agent.runtime.cancel import reset_cancel_check, set_cancel_check
from agent.runtime.job_events import reset_job_event_sink, set_job_event_sink
from agent.service import run_ops_structured
from api.schemas import (
    ArtifactSummary,
    JobDetail,
    JobSummary,
    OpsEventSummary,
    OpsRunRequest,
)
from db import store as db_store
from db.paths import WORKSPACES_DIR
from db.store import resolve_artifact_path
from ops_jobs.findings import parse_markdown_findings
from ops_jobs.report import build_report_summary
from review.models import Finding
from review.service import get_review_service

router = APIRouter(prefix="/ops", tags=["ops"])

_SENTINEL = object()


def _sse(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


def _default_workspace(job_id: str) -> str:
    path = WORKSPACES_DIR / job_id
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


def _review_enabled() -> bool:
    return (os.getenv("SECOPS_REVIEW_ENABLED", "1") or "1").strip() not in {"0", "false", "False"}


def _apply_review(findings: dict[str, Any], job_id: str) -> dict[str, Any]:
    """对扫描发现执行交叉研判，采纳项进入 findings，存疑项归入 excluded_findings。

    返回过滤后的 findings 字典；研判运行结果已由 ReviewService 持久化。
    """
    raw = findings.get("findings") or []
    if not raw or not _review_enabled():
        return findings

    svc = get_review_service()
    finding_objs = [Finding.from_dict(f) for f in raw if isinstance(f, dict)]
    run = svc.review_findings(finding_objs, job_id=job_id)

    accepted = [f.model_dump() for f in svc.accepted_findings(run)]
    excluded = list(findings.get("excluded_findings") or [])
    for res in svc.suspicious_findings(run):
        excluded.append(
            {
                **res.scan_conclusion.model_dump(),
                "excluded_reason": res.reason,
                "review_evidence": res.review_judgment.evidence,
            }
        )

    return {"findings": accepted, "excluded_findings": excluded}


def _job_to_summary(job) -> JobSummary:
    return JobSummary(
        id=job.id,
        agent_id=job.agent_id,
        label=job.label,
        request=job.request,
        workspace=job.workspace,
        status=job.status,
        report_path=job.report_path,
        findings_path=job.findings_path,
        summary_path=job.summary_path,
        error=job.error,
        created_at=job.created_at.isoformat() if job.created_at else None,
        finished_at=job.finished_at.isoformat() if job.finished_at else None,
    )


def _run_ops_stream(body: OpsRunRequest) -> Iterator[str]:
    q: queue.Queue[Any] = queue.Queue()
    cancelled = {"flag": False}

    job = db_store.create_job(
        agent_id=body.agent_id,
        label=body.label,
        request=body.request,
        workspace="",  # filled below
    )
    workspace = (body.workspace or "").strip() or _default_workspace(job.id)
    # 回写 workspace
    from db.database import session_scope
    from db.models import OpsJob

    with session_scope() as session:
        row = session.get(OpsJob, job.id)
        if row:
            row.workspace = workspace

    def sink(
        *,
        kind: str,
        message: str = "",
        stage: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        item = {
            "kind": kind,
            "message": message,
            "stage": stage,
            "payload": payload or {},
            "job_id": job.id,
        }
        try:
            # 结果事件 payload 过大，DB 只存摘要
            db_payload = payload or {}
            if kind == "result":
                db_payload = {
                    "succeeded": db_payload.get("succeeded"),
                    "paths": db_payload.get("paths"),
                    "summary": db_payload.get("summary"),
                }
            db_store.append_event(
                job.id,
                kind=kind,
                message=message,
                stage=stage,
                payload=db_payload,
            )
        except Exception:  # noqa: BLE001
            pass
        q.put(item)

    def worker() -> None:
        token = set_job_event_sink(sink)
        cancel_token = set_cancel_check(lambda: cancelled["flag"])
        try:
            sink(
                kind="status",
                message="started",
                stage="ops",
                payload={"agent_id": body.agent_id, "label": body.label, "job_id": job.id},
            )
            result = run_ops_structured(
                workspace,
                body.request,
                agent_id=body.agent_id,
                scope_label=body.label,
                clear_after=True,
            )
            findings = _apply_review(parse_markdown_findings(result.report), job.id)
            summary = build_report_summary(
                result.report,
                scope_summary=result.scope_summary,
                evidence_summary=result.evidence_summary,
                findings=findings,
            )
            paths = db_store.persist_job_outputs(
                job.id,
                report=result.report,
                findings=findings,
                summary=summary,
                scope_summary=result.scope_summary,
                evidence_summary=result.evidence_summary,
                succeeded=result.succeeded,
            )
            sink(
                kind="result",
                message="completed" if result.succeeded else "failed",
                stage="ops",
                payload={
                    "job_id": job.id,
                    "report": result.report,
                    "scope_summary": result.scope_summary,
                    "evidence_summary": result.evidence_summary,
                    "findings": findings,
                    "summary": summary,
                    "succeeded": result.succeeded,
                    "paths": paths,
                },
            )
        except Exception as exc:  # noqa: BLE001
            db_store.mark_job_failed(job.id, str(exc))
            sink(
                kind="error",
                message=str(exc),
                stage="ops",
                payload={"error": str(exc), "job_id": job.id},
            )
        finally:
            reset_job_event_sink(token)
            reset_cancel_check(cancel_token)
            q.put(_SENTINEL)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()

    yield _sse(
        "status",
        {
            "kind": "status",
            "message": "connected",
            "stage": "ops",
            "payload": {"job_id": job.id, "workspace": workspace},
        },
    )

    while True:
        item = q.get()
        if item is _SENTINEL:
            break
        kind = item.get("kind", "event")
        yield _sse(kind, item)

    yield _sse("done", {"kind": "done", "message": "stream_end", "payload": {"job_id": job.id}})


@router.post("/run")
def run_ops(body: OpsRunRequest):
    """启动运营任务并以 SSE 推送事件；结果写入 SQLite + data/artifacts。"""
    return StreamingResponse(
        _run_ops_stream(body),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/jobs", response_model=list[JobSummary])
def list_jobs(limit: int = 50):
    return [_job_to_summary(j) for j in db_store.list_jobs(limit=limit)]


@router.get("/jobs/{job_id}", response_model=JobDetail)
def get_job(job_id: str):
    job = db_store.get_job(job_id)
    if job is None:
        raise HTTPException(404, f"未找到任务: {job_id}")
    events = db_store.list_job_events(job_id)
    arts = db_store.list_job_artifacts(job_id)
    report = ""
    if job.report_path:
        try:
            report = resolve_artifact_path(job.report_path).read_text(encoding="utf-8")
        except OSError:
            report = ""
    return JobDetail(
        **_job_to_summary(job).model_dump(),
        report=report,
        summary_json=job.summary_json,
        scope_json=job.scope_json,
        evidence_json=job.evidence_json,
        events=[
            OpsEventSummary(
                id=e.id,
                kind=e.kind,
                message=e.message,
                stage=e.stage,
                payload_json=e.payload_json,
                created_at=e.created_at.isoformat() if e.created_at else None,
            )
            for e in events
        ],
        artifacts=[
            ArtifactSummary(
                id=a.id,
                job_id=a.job_id,
                name=a.name,
                type=a.type,
                mime_type=a.mime_type,
                storage_key=a.storage_key,
                size_bytes=a.size_bytes,
                created_at=a.created_at.isoformat() if a.created_at else None,
            )
            for a in arts
        ],
    )


@router.get("/artifacts/{artifact_id}/content")
def download_artifact(artifact_id: str):
    art = db_store.get_artifact(artifact_id)
    if art is None:
        raise HTTPException(404, f"未找到产物: {artifact_id}")
    path = resolve_artifact_path(art.storage_key)
    if not path.is_file():
        raise HTTPException(404, "产物文件不存在")
    return FileResponse(
        path,
        media_type=art.mime_type or "application/octet-stream",
        filename=art.name or path.name,
    )
