"""技能加载器。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from langchain.tools import tool
from agent.tools.registry import register_tool

from agent.config import get_settings

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)


@dataclass(frozen=True)
class SkillMeta:
    name: str
    description: str
    path: Path


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip("\"'")
    return meta, match.group(2).lstrip()


def discover_skills(skills_dir: Path | None = None) -> list[SkillMeta]:
    root = skills_dir or get_settings().skills_dir
    if not root.exists():
        return []
    skills: list[SkillMeta] = []
    for skill_md in sorted(root.glob("*/SKILL.md")):
        text = skill_md.read_text(encoding="utf-8")
        meta, _ = _parse_frontmatter(text)
        name = meta.get("name") or skill_md.parent.name
        description = meta.get("description") or f"Skill: {name}"
        skills.append(SkillMeta(name=name, description=description, path=skill_md))
    return skills


def skill_catalog_text(skills_dir: Path | None = None) -> str:
    skills = discover_skills(skills_dir)
    if not skills:
        return "(no skills registered)"
    return "\n".join(f"- {s.name}: {s.description}" for s in skills)


def load_skill_content(skill_name: str, skills_dir: Path | None = None) -> str:
    skills = {s.name: s for s in discover_skills(skills_dir)}
    skill = skills.get(skill_name)
    if skill is None:
        available = ", ".join(sorted(skills)) or "(none)"
        return f"Error: unknown skill '{skill_name}'. Available: {available}"
    text = skill.path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(text)
    header = (
        f"# Skill loaded: {meta.get('name', skill_name)}\n"
        f"Description: {meta.get('description', '')}\n\n"
    )
    return header + body


@register_tool("list_skills")
@tool("list_skills")
def list_skills() -> str:
    """列出可用运营技能。"""
    skills = discover_skills()
    payload = [{"name": s.name, "description": s.description} for s in skills]
    return json.dumps({"skills": payload, "count": len(payload)}, ensure_ascii=False, indent=2)


@register_tool("load_skill")
@tool("load_skill")
def load_skill(skill_name: str) -> str:
    """加载指定技能说明。

    Args:
        skill_name: 如 asset-recon、vuln-scan、ops-report。
    """
    return load_skill_content(skill_name)


SKILL_TOOLS = [list_skills, load_skill]
