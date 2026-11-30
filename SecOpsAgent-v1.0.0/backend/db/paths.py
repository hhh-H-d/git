"""项目路径与数据目录。"""

from __future__ import annotations

from pathlib import Path

# 仓库根目录（含 main.py / data / frontend）
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
ARTIFACTS_DIR = DATA_DIR / "artifacts"
WORKSPACES_DIR = DATA_DIR / "workspaces"
DEFAULT_DB_PATH = DATA_DIR / "secops.db"


def ensure_data_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)
