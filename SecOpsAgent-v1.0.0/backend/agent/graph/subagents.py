"""子智能体：将子 Agent 包装为工具供主 Agent 委派调用。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable

from langchain.tools import tool
from langchain_core.messages import HumanMessage

from agent.models import AgentDefinition, SkillDefinition
from agent.runtime.context_guard import MAX_SUBAGENT_RESULT_CHARS, truncate_text
from agent.trace import build_subagent_trace_payload, parse_turn_trace, slice_turn_messages

if TYPE_CHECKING:
    from llm.service import LLMService

GraphFactory = Callable[..., Any]


def resolve_delegate_tool_name(subagent: AgentDefinition) -> str:
    if subagent.delegate_tool_name:
        return subagent.delegate_tool_name
    return f"delegate_{subagent.id}"


def describe_delegate_tool(subagent: AgentDefinition) -> dict[str, str]:
    name = resolve_delegate_tool_name(subagent)
    description = subagent.description or f"委派任务给子智能体「{subagent.name}」"
    return {"name": name, "description": description}


def attach_runtime_tools(agents: dict[str, AgentDefinition]) -> None:
    for agent in agents.values():
        runtime = list(agent.tools)
        for sub_id in agent.subagents:
            sub = agents.get(sub_id)
            if sub is None:
                continue
            delegate_name = resolve_delegate_tool_name(sub)
            if delegate_name not in runtime:
                runtime.append(delegate_name)
        agent.runtime_tools = runtime


def build_subagent_tools(
    parent: AgentDefinition,
    all_agents: dict[str, AgentDefinition],
    skills: dict[str, SkillDefinition],
    llm_service: LLMService,
    graph_factory: GraphFactory,
) -> list[Any]:
    """为主 Agent 构建子智能体委派工具列表。"""
    tools: list[Any] = []
    for sub_id in parent.subagents:
        sub_def = all_agents.get(sub_id)
        if sub_def is None:
            continue
        sub_graph = graph_factory(
            sub_def,
            skills,
            llm_service,
            as_subagent=True,
        )
        meta = describe_delegate_tool(sub_def)
        tools.append(_wrap_subagent_as_tool(sub_graph, meta["name"], meta["description"]))
    return tools


def _extract_last_message_content(result: dict) -> str:
    messages = result.get("messages") or []
    if not messages:
        return "子智能体未返回结果"
    last = messages[-1]
    content = getattr(last, "content", last)
    if isinstance(content, str):
        return content
    return str(content)


def _wrap_subagent_as_tool(subagent_graph: Any, tool_name: str, description: str):
    @tool(tool_name, description=description)
    def call_subagent(query: str) -> str:
        """将任务委派给子智能体执行并返回摘要结果。"""
        result = subagent_graph.invoke({"messages": [HumanMessage(content=query)]})
        summary = _extract_last_message_content(result)
        summary = truncate_text(summary, MAX_SUBAGENT_RESULT_CHARS, label="子智能体结果")
        turn_messages = slice_turn_messages(result.get("messages") or [])
        nested_steps, _ = parse_turn_trace(turn_messages)
        return build_subagent_trace_payload(summary, nested_steps)

    return call_subagent
