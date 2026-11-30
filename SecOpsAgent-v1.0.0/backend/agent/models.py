"""Agent 相关数据模型（从 Markdown 配置解析）。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class LLMBinding(BaseModel):
    """Agent 绑定的 LLM（未设置则使用全局默认）。"""

    provider_id: str | None = None
    model: str | None = None
    temperature: float | None = None


class AgentDefinition(BaseModel):
    """从 agents/*.md 解析出的智能体定义。"""

    id: str = Field(description="智能体 ID，对应文件名（不含扩展名）")
    name: str = Field(description="显示名称")
    description: str = Field(default="", description="智能体描述")
    llm: LLMBinding | None = None
    model: str | None = None
    temperature: float | None = None
    tools: list[str] = Field(default_factory=list)
    subagents: list[str] = Field(
        default_factory=list,
        description="子智能体 ID 列表，运行时包装为委派工具",
    )
    delegate_tool_name: str | None = Field(
        default=None,
        description="作为子智能体被委派时的工具名",
    )
    runtime_tools: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    mcp: bool = Field(
        default=False,
        description="是否挂载已启用的 MCP 工具（通常仅主 Agent 开启）",
    )
    hitl_enabled: bool = False
    system_prompt: str = ""
    file_path: str | None = None
    updated_at: datetime | None = None


class SkillDefinition(BaseModel):
    """从 skills/*/SKILL.md 解析出的 Skill 定义。"""

    id: str
    name: str
    description: str = ""
    content: str = ""
    file_path: str | None = None
