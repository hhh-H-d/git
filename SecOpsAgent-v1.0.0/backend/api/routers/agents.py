"""Agent 列表与对话。"""

from __future__ import annotations

import json
import queue
import threading
from typing import Any, Iterator

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from agent.graph.subagents import resolve_delegate_tool_name
from agent.runtime.job_events import reset_job_event_sink, set_job_event_sink
from agent.service import get_agent_service, last_ai_text
from agent.tools import clear_workspace, list_tool_descriptions, set_workspace
from api.schemas import (
    AgentSummary,
    ChatRequest,
    ChatResponse,
    SkillSummary,
    SubagentSummary,
    ToolSummary,
)

router = APIRouter(tags=["agents"])

_SENTINEL = object()


def _sse(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


def _resolve_chat_workspace(raw: str) -> str:
    from db.paths import WORKSPACES_DIR
    from db.store import new_id

    workspace = (raw or "").strip()
    if not workspace:
        return str(WORKSPACES_DIR / f"chat-{new_id(8)}")
    path = Path(workspace)
    if path.is_absolute():
        return str(path)
    return str(WORKSPACES_DIR / workspace)


def _chat_http_error(exc: Exception) -> HTTPException:
    msg = str(exc)
    lower = msg.lower()
    if isinstance(exc, ValueError):
        return HTTPException(status_code=400, detail=msg)
    if "authentication" in lower or "api key" in lower or "401" in lower:
        return HTTPException(
            status_code=400,
            detail="LLM 鉴权失败：请到「系统设置」填写有效的 OpenAI 兼容 API Key（当前 Key 无效或为占位符）。",
        )
    if "connection" in lower or "timeout" in lower or "connect" in lower:
        return HTTPException(status_code=502, detail=f"无法连接模型服务：{msg}")
    return HTTPException(status_code=500, detail=msg)


def _to_summary(agent, all_agents: dict) -> AgentSummary:
    details: list[SubagentSummary] = []
    for sub_id in agent.subagents:
        sub = all_agents.get(sub_id)
        if sub is None:
            continue
        details.append(
            SubagentSummary(
                id=sub.id,
                name=sub.name,
                description=sub.description,
                delegate_tool_name=resolve_delegate_tool_name(sub),
            )
        )
    return AgentSummary(
        id=agent.id,
        name=agent.name,
        description=agent.description,
        tools=agent.tools,
        subagents=agent.subagents,
        subagent_details=details,
        runtime_tools=agent.runtime_tools or agent.tools,
        delegate_tool_name=agent.delegate_tool_name,
        is_subagent="subagent" in (agent.tags or []),
        skills=agent.skills,
        tags=agent.tags,
    )


@router.get("/agents", response_model=list[AgentSummary])
def list_agents():
    svc = get_agent_service()
    registry = {a.id: a for a in svc.list_agents()}
    return [_to_summary(a, registry) for a in svc.list_agents()]


@router.get("/agents/{agent_id}", response_model=AgentSummary)
def get_agent(agent_id: str):
    svc = get_agent_service()
    agent = svc.get_agent(agent_id)
    if agent is None:
        raise HTTPException(404, f"未找到智能体: {agent_id}")
    registry = {a.id: a for a in svc.list_agents()}
    return _to_summary(agent, registry)


@router.get("/tools", response_model=list[ToolSummary])
def list_tools():
    builtin = [ToolSummary(**item) for item in list_tool_descriptions()]
    try:
        from mcp_hub.service import list_attached_tool_summaries

        for item in list_attached_tool_summaries():
            builtin.append(
                ToolSummary(
                    name=item["name"],
                    description=item.get("description") or "",
                )
            )
    except Exception:  # noqa: BLE001
        pass
    return builtin


@router.get("/skills", response_model=list[SkillSummary])
def list_skills():
    svc = get_agent_service()
    return [
        SkillSummary(id=s.id, name=s.name, description=s.description)
        for s in svc.list_skills()
    ]


_STREAM_EVENTS = {
    "start",
    "step",
    "token",
    "process_delta",
    "thinking_delta",
    "thinking_done",
    "done",
    "error",
    "interrupted",
}


def _run_chat_stream(agent_id: str, body: ChatRequest) -> Iterator[str]:
    q: queue.Queue[Any] = queue.Queue()
    svc = get_agent_service()
    if svc.get_agent(agent_id) is None:
        yield _sse("error", {"detail": f"未找到智能体: {agent_id}"})
        return

    workspace = _resolve_chat_workspace(body.workspace)

    def sink(
        *,
        kind: str,
        message: str = "",
        stage: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        q.put(
            {
                "kind": kind,
                "message": message,
                "stage": stage,
                "payload": payload or {},
            }
        )

    def worker() -> None:
        token = set_job_event_sink(sink)
        set_workspace(workspace)
        try:
            sink(kind="status", message="started", stage="chat", payload={"agent_id": agent_id})
            result_holder: dict[str, Any] = {}
            for result in svc.run_stream(
                agent_id,
                body.message,
                agent_name=agent_id,
                stage="chat",
                history=[h.model_dump() for h in body.history],
                thread_id=workspace,
            ):
                result_holder.update(result)
            text = str(result_holder.get("message") or last_ai_text(result_holder))
            steps = result_holder.get("steps") or []
            q.put(
                {
                    "kind": "result",
                    "message": "completed",
                    "stage": "chat",
                    "payload": {
                        "agent_id": agent_id,
                        "message": text,
                        "steps": steps,
                        "status": "completed",
                    },
                }
            )
        except Exception as exc:  # noqa: BLE001
            q.put({"kind": "error", "message": str(exc), "stage": "chat", "payload": {"detail": str(exc)}})
        finally:
            clear_workspace()
            reset_job_event_sink(token)
            q.put(_SENTINEL)

    threading.Thread(target=worker, daemon=True).start()

    while True:
        item = q.get()
        if item is _SENTINEL:
            break
        kind = item.get("kind", "event")
        if kind in _STREAM_EVENTS:
            yield _sse(kind, item.get("payload") or item)
        elif kind == "dialogue":
            yield _sse("dialogue", item)
        elif kind == "result":
            yield _sse("result", item.get("payload") or item)
        elif kind == "error":
            yield _sse("error", item.get("payload") or item)
        elif kind == "status":
            yield _sse("status", item)
        else:
            yield _sse(kind, item)

    # 流式 done/result 已包含完整 message 与 steps；勿再发送空 done 以免前端覆盖 steps


@router.post("/agents/{agent_id}/chat", response_model=ChatResponse)
def chat(agent_id: str, body: ChatRequest):
    svc = get_agent_service()
    if svc.get_agent(agent_id) is None:
        raise HTTPException(404, f"未找到智能体: {agent_id}")
    workspace = _resolve_chat_workspace(body.workspace)
    set_workspace(workspace)
    try:
        result = svc.run(
            agent_id,
            body.message,
            agent_name=agent_id,
            stage="chat",
            history=[h.model_dump() for h in body.history],
            thread_id=workspace,
        )
        text = last_ai_text(result)
        return ChatResponse(agent_id=agent_id, message=text, status="completed")
    except Exception as exc:
        raise _chat_http_error(exc) from exc
    finally:
        clear_workspace()


@router.post("/agents/{agent_id}/chat/stream")
def chat_stream(agent_id: str, body: ChatRequest):
    """SSE 流式对话：推送 thinking、tool、token 与最终结果。"""
    svc = get_agent_service()
    if svc.get_agent(agent_id) is None:
        raise HTTPException(404, f"未找到智能体: {agent_id}")
    return StreamingResponse(
        _run_chat_stream(agent_id, body),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
