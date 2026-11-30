"""跨平台路径解析：相对路径一律相对项目根目录。"""

from __future__ import annotations

import sys
from pathlib import Path

from db.paths import PROJECT_ROOT

# 本地第三方二进制目录（相对项目根）
BIN_DIR = PROJECT_ROOT / "bin"
DEFAULT_FSCAN_REL = "bin/fscan"


def resolve_project_path(raw: str | Path) -> Path:
    """将相对路径解析为项目根下的绝对路径；绝对路径原样返回。"""
    path = Path(raw).expanduser()
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def resolve_fscan_executable(raw: str | None = None) -> Path | str:
    """解析 fscan 可执行文件路径。

    - 含路径分隔符或以 ``.`` 开头：相对 **项目根** 解析（如 ``bin/fscan``）
    - 纯命令名（如 ``fscan``）：交给 PATH 查找
    - Windows 下若 ``bin/fscan`` 不存在，自动尝试 ``bin/fscan.exe``
    """
    value = (raw or DEFAULT_FSCAN_REL).strip() or DEFAULT_FSCAN_REL
    normalized = value.replace("\\", "/")

    if "/" not in normalized and not value.startswith("."):
        return value

    candidate = resolve_project_path(value)
    if candidate.exists():
        return candidate

    if sys.platform == "win32" and candidate.suffix.lower() != ".exe":
        exe = candidate.with_suffix(".exe")
        if exe.exists():
            return exe

    return candidate


# 兼容旧名
DEFAULT_AFROG_REL = DEFAULT_FSCAN_REL
resolve_afrog_executable = resolve_fscan_executable
