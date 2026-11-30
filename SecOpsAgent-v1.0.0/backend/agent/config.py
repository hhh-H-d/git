"""Agent 模块配置：路径与数据库中的应用设置。"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

# backend/agent/ 模块根目录
AGENT_MODULE_DIR = Path(__file__).resolve().parent
AGENTS_DIR = AGENT_MODULE_DIR / "agents"
SKILLS_DIR = AGENT_MODULE_DIR / "skills"
TOOLS_DIR = AGENT_MODULE_DIR / "tools"


class Settings:
    """运行时设置（来自 SQLite app 配置 + 代码默认）。"""

    def __init__(
        self,
        *,
        fscan_path: str,
        fscan_timeout: int,
        quake_base_url: str,
        default_workspace: str,
        data_dir: str,
        database_url: str,
    ) -> None:
        self.fscan_path = fscan_path
        self.fscan_timeout = fscan_timeout
        self.quake_base_url = quake_base_url
        self.default_workspace = default_workspace
        self.data_dir = data_dir
        self.database_url = database_url

    @property
    def package_root(self) -> Path:
        return AGENT_MODULE_DIR

    @property
    def skills_dir(self) -> Path:
        return SKILLS_DIR

    @property
    def agents_dir(self) -> Path:
        return AGENTS_DIR

    @property
    def resolved_fscan_path(self) -> str:
        from agent.paths import resolve_fscan_executable

        resolved = resolve_fscan_executable(self.fscan_path)
        return str(resolved)

    # 兼容旧属性名
    @property
    def afrog_path(self) -> str:
        return self.fscan_path

    @property
    def afrog_timeout(self) -> int:
        return self.fscan_timeout

    @property
    def resolved_afrog_path(self) -> str:
        return self.resolved_fscan_path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    from db.app_settings import get_app_config

    app = get_app_config()
    return Settings(
        fscan_path=app.fscan_path,
        fscan_timeout=app.fscan_timeout,
        quake_base_url=app.quake_base_url,
        default_workspace=app.default_workspace,
        data_dir=app.data_dir,
        database_url=app.database_url,
    )
