"""从 agents/、skills/ 目录加载 Markdown 配置。"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import yaml

from agent.config import AGENTS_DIR, SKILLS_DIR
from agent.graph.subagents import attach_runtime_tools
from agent.models import AgentDefinition, LLMBinding, SkillDefinition

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _parse_frontmatter(content: str) -> tuple[dict, str]:
    match = _FRONTMATTER_RE.match(content)
    if not match:
        return {}, content.strip()
    meta = yaml.safe_load(match.group(1)) or {}
    body = content[match.end() :].strip()
    return meta, body


def _file_mtime(path: Path) -> datetime:
    return datetime.fromtimestamp(path.stat().st_mtime).astimezone()


def load_agent(path: Path) -> AgentDefinition:
    """加载单个 agent 定义文件（*.md）。"""
    raw = path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(raw)
    agent_id = path.stem

    llm = None
    if meta.get("llm"):
        llm_data = dict(meta["llm"])
        if "provider" in llm_data and "provider_id" not in llm_data:
            llm_data["provider_id"] = llm_data.pop("provider")
        llm = LLMBinding.model_validate(llm_data)

    hitl = meta.get("hitl")
    if isinstance(hitl, dict):
        hitl_enabled = bool(hitl.get("enabled", False))
    elif isinstance(hitl, bool):
        hitl_enabled = hitl
    else:
        hitl_enabled = bool(meta.get("hitl_enabled", False))

    mcp_flag = meta.get("mcp")
    if isinstance(mcp_flag, bool):
        mcp_enabled = mcp_flag
    else:
        mcp_enabled = bool(meta.get("mcp_enabled", False))

    return AgentDefinition(
        id=agent_id,
        name=meta.get("name", agent_id),
        description=meta.get("description", ""),
        llm=llm,
        model=meta.get("model"),
        temperature=meta.get("temperature"),
        tools=meta.get("tools") or [],
        subagents=meta.get("subagents") or [],
        delegate_tool_name=meta.get("delegate_tool_name"),
        skills=meta.get("skills") or [],
        tags=meta.get("tags") or [],
        mcp=mcp_enabled,
        hitl_enabled=hitl_enabled,
        system_prompt=body,
        file_path=str(path),
        updated_at=_file_mtime(path),
    )


def load_all_agents(agents_dir: Path | None = None) -> dict[str, AgentDefinition]:
    root = agents_dir or AGENTS_DIR
    agents: dict[str, AgentDefinition] = {}
    if not root.exists():
        return agents
    for path in sorted(root.glob("*.md")):
        agent = load_agent(path)
        agents[agent.id] = agent
    attach_runtime_tools(agents)
    return agents


def load_skill(skill_dir: Path) -> SkillDefinition | None:
    skill_file = skill_dir / "SKILL.md"
    if not skill_file.exists():
        return None
    raw = skill_file.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(raw)
    skill_id = skill_dir.name
    return SkillDefinition(
        id=skill_id,
        name=meta.get("name", skill_id),
        description=meta.get("description", ""),
        content=body,
        file_path=str(skill_file),
    )


def load_all_skills(skills_dir: Path | None = None) -> dict[str, SkillDefinition]:
    root = skills_dir or SKILLS_DIR
    skills: dict[str, SkillDefinition] = {}
    if not root.exists():
        return skills
    for path in sorted(root.iterdir()):
        if not path.is_dir():
            continue
        skill = load_skill(path)
        if skill:
            skills[skill.id] = skill
    return skills


def build_system_prompt(agent: AgentDefinition, skills: dict[str, SkillDefinition]) -> str:
    """将 agent 正文与绑定 Skills 合并为完整 system prompt。"""
    parts = [agent.system_prompt.strip()]

    bound = [skills[sid] for sid in agent.skills if sid in skills]
    if bound:
        parts.append("\n\n## 可用 Skills\n")
        parts.append("以下 Skill 提供专项工作流指引，在相关场景下请严格遵循：\n")
        for skill in bound:
            parts.append(f"\n### Skill: {skill.name}\n")
            if skill.description:
                parts.append(f"**触发场景**: {skill.description}\n\n")
            parts.append(skill.content.strip())
            parts.append("\n")

    parts.append(
        "\n\n## 推理约束\n"
        "1. 思考应简洁、有目的性，避免重复已验证结论。\n"
        "2. 连续多步无新信息时，立即基于已有信息给出最终回答。\n"
        "3. 确定需要调用工具时，直接调用，不要反复论证。\n"
        "4. 每次只调用 1 个工具；必须等该工具成功返回结果后，再调用下一个工具。"
        "若工具调用失败，先修复并重试同一工具，不要切换到其他工具。\n"
    )
    return "\n".join(parts).strip()
