"""fscan 路径解析测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from agent.paths import DEFAULT_FSCAN_REL, resolve_fscan_executable, resolve_project_path
from db.paths import PROJECT_ROOT


def test_resolve_project_path():
    p = resolve_project_path("bin/fscan")
    assert p == (PROJECT_ROOT / "bin" / "fscan").resolve()


def test_default_fscan_rel_is_project_local():
    assert DEFAULT_FSCAN_REL == "bin/fscan"
    resolved = resolve_fscan_executable("bin/fscan")
    assert Path(resolved) == (PROJECT_ROOT / "bin" / "fscan").resolve()


def test_bare_command_name_passthrough():
    assert resolve_fscan_executable("fscan") == "fscan"
