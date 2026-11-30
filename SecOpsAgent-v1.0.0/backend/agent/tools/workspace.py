"""任务工作区：扫描产物与报告输出目录。"""

from __future__ import annotations

from contextvars import ContextVar, Token
from pathlib import Path

from agent.config import get_settings


class Workspace:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relpath: str) -> Path:
        rel = (relpath or "").strip().lstrip("/")
        if not rel or ".." in Path(rel).parts:
            raise ValueError(f"非法路径: {relpath}")
        target = (self.root / rel).resolve()
        if not str(target).startswith(str(self.root)):
            raise ValueError(f"路径越界: {relpath}")
        return target


_workspace: ContextVar[Workspace | None] = ContextVar("secops_workspace", default=None)


def set_workspace(path: str | Path) -> Workspace:
    ws = Workspace(Path(path))
    _workspace.set(ws)
    return ws


def get_workspace() -> Workspace:
    current = _workspace.get()
    if current is not None:
        return current
    cfg = get_settings()
    default = cfg.default_workspace or "/tmp/secops-workspace"
    return set_workspace(default)


def clear_workspace(token: Token | None = None) -> None:
    if token is not None:
        _workspace.reset(token)
    else:
        _workspace.set(None)
