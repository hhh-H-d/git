"""系统路由。"""

from __future__ import annotations

from fastapi import APIRouter

from agent.service import get_agent_service
from api.schemas import HealthResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health():
    from db.paths import DEFAULT_DB_PATH

    svc = get_agent_service()
    return HealthResponse(
        status="ok",
        agents=len(svc.list_agents()),
        tools=len(svc.list_tools()),
        db=str(DEFAULT_DB_PATH),
    )


@router.post("/reload")
def reload_config():
    svc = get_agent_service()
    svc.reload()
    return {
        "ok": True,
        "agents": [a.id for a in svc.list_agents()],
        "tools": svc.list_tools(),
    }
