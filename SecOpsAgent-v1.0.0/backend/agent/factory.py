"""Agent 工厂：根据 Markdown 定义编译 LangGraph Agent。"""

from __future__ import annotations

import threading
from typing import Any

from langchain.agents import create_agent

from agent.graph.subagents import build_subagent_tools
from agent.loader import build_system_prompt
from agent.models import AgentDefinition, SkillDefinition
from agent.graph.repair_tool_calls import build_repair_orphan_tool_calls_middleware
from agent.graph.single_tool import build_single_tool_call_middleware
from agent.runtime.context_guard import build_context_middleware
from agent.tools import get_tools
from llm.service import LLMService

_graph_cache: dict[str, Any] = {}
_graph_cache_lock = threading.Lock()


def clear_agent_graph_cache() -> None:
    with _graph_cache_lock:
        _graph_cache.clear()


def _cache_key(agent_id: str, *, as_subagent: bool) -> str:
    return f"{agent_id}:sub" if as_subagent else agent_id


def _attach_mcp_tools(agent: AgentDefinition, tools: list[Any]) -> None:
    try:
        from mcp_hub.service import get_mcp_tools_for_agent

        mcp_tools = get_mcp_tools_for_agent(agent.id, mcp_enabled=bool(agent.mcp))
        if not mcp_tools:
            return
        existing = {getattr(t, "name", None) for t in tools}
        for tool in mcp_tools:
            name = getattr(tool, "name", None)
            if name and name not in existing:
                tools.append(tool)
                existing.add(name)
    except Exception:  # noqa: BLE001 — MCP 失败不阻断 Agent
        pass


def create_agent_from_definition(
    agent: AgentDefinition,
    skills: dict[str, SkillDefinition],
    llm_service: LLMService | None = None,
    *,
    use_cache: bool = True,
    all_agents: dict[str, AgentDefinition] | None = None,
    as_subagent: bool = False,
):
    """根据 AgentDefinition 创建 LangChain create_agent 图。"""
    cache_key = _cache_key(agent.id, as_subagent=as_subagent)

    with _graph_cache_lock:
        if use_cache and cache_key in _graph_cache:
            return _graph_cache[cache_key]

    llm_svc = llm_service or LLMService()
    llm = llm_svc.create_chat_model_for_agent(agent)
    tools = get_tools(agent.tools)

    _attach_mcp_tools(agent, tools)

    if not as_subagent and agent.subagents and all_agents:
        tools = [
            *tools,
            *build_subagent_tools(
                agent,
                all_agents,
                skills,
                llm_svc,
                create_agent_from_definition,
            ),
        ]

    system_prompt = build_system_prompt(agent, skills)
    middleware = [
        build_repair_orphan_tool_calls_middleware(),
        *build_context_middleware(llm),
        build_single_tool_call_middleware(),
    ]

    graph = create_agent(
        model=llm,
        tools=tools,
        system_prompt=system_prompt,
        middleware=middleware,
    )

    if use_cache:
        with _graph_cache_lock:
            _graph_cache[cache_key] = graph
    return graph
