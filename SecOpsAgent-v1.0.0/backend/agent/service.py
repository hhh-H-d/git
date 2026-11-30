"""Agent 服务层：加载、编译与运行。"""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage

from agent.factory import clear_agent_graph_cache, create_agent_from_definition
from agent.loader import load_all_agents, load_all_skills
from agent.models import AgentDefinition, SkillDefinition
from agent.runtime.cancel import JobCancelled
from agent.runtime.evidence import clear_ledger, get_ledger, reset_ledger
from agent.runtime.invoke import invoke_agent_with_dialogue, stream_agent_with_dialogue
from agent.runtime.job_events import emit_agent
from agent.runtime.result import OpsRunResult
from agent.runtime.scope import clear_scope, get_scope, reset_scope
from agent.tools import clear_workspace, list_tools as list_registered_tools, set_workspace
from llm.service import LLMService

DEFAULT_SUPERVISOR_ID = "网络安全运营经理"


def last_ai_text(result: dict[str, Any]) -> str:
    messages = result.get("messages") or []
    for msg in reversed(messages):
        if isinstance(msg, AIMessage):
            content = msg.content
            if isinstance(content, str) and content.strip():
                return content
            if isinstance(content, list):
                texts = [
                    b.get("text", "")
                    for b in content
                    if isinstance(b, dict) and b.get("type") == "text"
                ]
                joined = "\n".join(t for t in texts if t)
                if joined.strip():
                    return joined
        elif isinstance(msg, dict) and msg.get("role") == "assistant":
            content = msg.get("content", "")
            if isinstance(content, str) and content.strip():
                return content
        content = getattr(msg, "content", None)
        if isinstance(content, str) and content.strip() and type(msg).__name__ == "AIMessage":
            return content
    return ""


class AgentService:
    """SecOpsAgent 服务（Markdown Agent + create_agent + subagents-as-tools）。"""

    def __init__(self, llm_service: LLMService | None = None):
        self.llm = llm_service or LLMService()
        self.reload()

    def reload(self) -> None:
        import agent.tools  # noqa: F401 — 触发工具注册

        self._agents = load_all_agents()
        self._skills = load_all_skills()
        clear_agent_graph_cache()

    def list_agents(self) -> list[AgentDefinition]:
        return list(self._agents.values())

    def get_agent(self, agent_id: str) -> AgentDefinition | None:
        return self._agents.get(agent_id)

    def list_skills(self) -> list[SkillDefinition]:
        return list(self._skills.values())

    def list_tools(self) -> list[str]:
        return list_registered_tools()

    def _require_agent(self, agent_id: str) -> AgentDefinition:
        agent = self.get_agent(agent_id)
        if agent is None:
            raise ValueError(f"未找到智能体: {agent_id}")
        return agent

    def get_graph(self, agent_id: str, *, as_subagent: bool = False):
        agent = self._require_agent(agent_id)
        return create_agent_from_definition(
            agent,
            self._skills,
            self.llm,
            all_agents=self._agents,
            as_subagent=as_subagent,
        )

    def run(
        self,
        agent_id: str,
        message: str,
        *,
        agent_name: str | None = None,
        stage: str | None = None,
        history: list[dict[str, Any]] | None = None,
        thread_id: str | None = None,
    ) -> dict[str, Any]:
        graph = self.get_graph(agent_id)
        return invoke_agent_with_dialogue(
            graph,
            message,
            agent_name=agent_name or agent_id,
            stage=stage,
            history=history,
        )

    def run_stream(
        self,
        agent_id: str,
        message: str,
        *,
        agent_name: str | None = None,
        stage: str | None = None,
        history: list[dict[str, Any]] | None = None,
        thread_id: str | None = None,
    ):
        graph = self.get_graph(agent_id)
        yield from stream_agent_with_dialogue(
            graph,
            message,
            agent_name=agent_name or agent_id,
            stage=stage,
            history=history,
            thread_id=thread_id,
        )


_service: AgentService | None = None


def get_agent_service() -> AgentService:
    global _service
    if _service is None:
        _service = AgentService()
    return _service


def run_ops_structured(
    workspace: str,
    request: str,
    *,
    agent_id: str = DEFAULT_SUPERVISOR_ID,
    clear_after: bool = True,
    scope_label: str | None = None,
) -> OpsRunResult:
    """高层入口：绑定工作区、运行 Supervisor、返回结构化结果。"""
    set_workspace(workspace)
    ledger_token = reset_ledger()
    scope_token = reset_scope()
    succeeded = False
    try:
        svc = get_agent_service()
        label = (scope_label or "secops-target").strip() or "secops-target"
        user_message = (
            f"请对以下目标执行完整网络安全运营流程"
            f"（资产侦查 → 漏洞扫描 → 汇总报告）。\n"
            f"目标标识: {label}\n"
            f"要求: scan 阶段由 fscan 扫描并在回复中列出命中；"
            f"最终报告收录扫描命中，并注明未经人工二次验证。\n"
            f"运营需求: {request}"
        )
        emit_agent("supervisor", phase="start", parent="worker", stage="ops", message="启动 Supervisor")
        try:
            result = svc.run(agent_id, user_message, agent_name="supervisor", stage="ops")
        except JobCancelled:
            emit_agent("supervisor", phase="end", parent="worker", status="cancelled", stage="ops")
            raise

        text = last_ai_text(result)
        succeeded = True
        emit_agent("supervisor", phase="end", parent="worker", status="succeeded", stage="ops")
        return OpsRunResult(
            report=text,
            scope_summary=get_scope().summary(),
            evidence_summary=get_ledger().summary(),
            succeeded=succeeded,
        )
    finally:
        clear_scope(scope_token)
        clear_ledger(ledger_token)
        if clear_after:
            clear_workspace()


def run_ops(
    workspace: str,
    request: str,
    *,
    agent_id: str = DEFAULT_SUPERVISOR_ID,
    clear_after: bool = True,
    scope_label: str | None = None,
) -> str:
    return run_ops_structured(
        workspace,
        request,
        agent_id=agent_id,
        clear_after=clear_after,
        scope_label=scope_label,
    ).report
