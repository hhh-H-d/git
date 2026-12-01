"""FastAPI 应用入口。"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import agents, mcp, ops, review, settings, system


@asynccontextmanager
async def lifespan(app: FastAPI):
    from agent.service import get_agent_service
    from config.env_migrate import migrate_env_to_database
    from db.database import init_db
    from db.paths import ensure_data_dirs
    from mcp_hub.defaults import ensure_builtin_servers

    ensure_data_dirs()
    init_db()
    migrate_env_to_database()
    ensure_builtin_servers()
    get_agent_service()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="SecOpsAgent",
        description="网络安全运营 Agent API",
        version="0.1.0",
        lifespan=lifespan,
    )
    raw = (os.getenv("CORS_ORIGINS") or "").strip()
    origins = [o.strip() for o in raw.split(",") if o.strip()] if raw else ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(system.router, prefix="/api")
    app.include_router(settings.router, prefix="/api")
    app.include_router(mcp.router, prefix="/api")
    app.include_router(agents.router, prefix="/api")
    app.include_router(ops.router, prefix="/api")
    app.include_router(review.router, prefix="/api")
    return app


app = create_app()
