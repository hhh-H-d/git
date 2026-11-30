"""SecOpsAgent API 入口。

开发 / 部署（后端 :8000，前端另开 Vite :5173）:
    ./scripts/deploy.sh all
    # 或
    ./scripts/service.sh start all
    # 或
    python main.py

说明见 docs/deploy.md。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from api.app import app  # noqa: E402

__all__ = ["app"]


def _env_flag(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip().lower()


def run() -> None:
    """启动 Uvicorn（默认开发热重载）。"""
    import uvicorn

    host = (os.getenv("SECOPS_HOST") or "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.getenv("SECOPS_PORT") or "8000")
    want_reload = _env_flag("SECOPS_RELOAD", "1") in {"1", "true", "yes", "on"}

    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=want_reload,
        reload_dirs=[str(BACKEND)] if want_reload else None,
        reload_includes=["*.py"] if want_reload else None,
        reload_excludes=["*/.venv/*", "*/site-packages/*", "*/__pycache__/*"]
        if want_reload
        else None,
    )


if __name__ == "__main__":
    run()
