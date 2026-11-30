"""SecOpsAgent 基础测试。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from ops_jobs.findings import parse_markdown_findings


def test_parse_markdown_findings() -> None:
    report = """
# 报告

## 机器可读发现
```json
{
  "findings": [{"index": 1, "severity": "high", "title": "test"}],
  "excluded_findings": []
}
```
"""
    parsed = parse_markdown_findings(report)
    assert len(parsed["findings"]) == 1
    assert parsed["findings"][0]["severity"] == "high"


def test_parse_turn_trace() -> None:
    from agent.trace import parse_turn_trace, slice_turn_messages

    messages = [
        HumanMessage(content="query"),
        AIMessage(
            content="",
            tool_calls=[{"name": "csmp_list_departments", "args": {}, "id": "t1"}],
        ),
        ToolMessage(content='{"code":"200"}', tool_call_id="t1", name="csmp_list_departments"),
        AIMessage(content="## 结果\n共 3 个单位"),
    ]
    turn = slice_turn_messages(messages)
    steps, final = parse_turn_trace(turn)
    assert final == "## 结果\n共 3 个单位"
    assert steps[0]["type"] == "tool_call"
    assert steps[0]["tool"] == "csmp_list_departments"
    assert steps[1]["type"] == "tool_result"


def test_parse_turn_trace_from_dict_messages() -> None:
    from langchain_core.messages import message_to_dict

    from agent.trace import parse_turn_trace, slice_turn_messages

    ai = AIMessage(
        content="",
        tool_calls=[{"name": "assets_list", "args": {"keyword": "算力"}, "id": "t1"}],
    )
    tool = ToolMessage(content="ok", tool_call_id="t1", name="assets_list")
    final = AIMessage(content="共 18 条资产")
    human = HumanMessage(content="查询资产")
    turn = slice_turn_messages(
        [
            message_to_dict(human),
            message_to_dict(ai),
            message_to_dict(tool),
            message_to_dict(final),
        ]
    )
    steps, message = parse_turn_trace(turn)
    assert message == "共 18 条资产"
    assert any(s.get("type") == "tool_call" and s.get("tool") == "assets_list" for s in steps)
    assert any(s.get("type") == "tool_result" for s in steps)


def test_quake_syntax_help_json() -> None:
    from agent.tools.quake_tools import quake_syntax_help

    data = json.loads(quake_syntax_help.invoke({}))
    assert "examples" in data


def test_load_markdown_agents() -> None:
    import agent.tools  # noqa: F401
    from agent.loader import load_all_agents, load_all_skills
    from agent.tools import list_tools

    agents = load_all_agents()
    skills = load_all_skills()
    tools = list_tools()

    assert "网络安全运营经理" in agents
    assert "资产侦查Agent" in agents
    assert "漏洞扫描Agent" in agents
    assert "验证Agent" not in agents
    assert "流量排查Agent" not in agents

    supervisor = agents["网络安全运营经理"]
    assert "资产侦查Agent" in supervisor.subagents
    assert "漏洞扫描Agent" in supervisor.subagents
    assert "验证Agent" not in supervisor.subagents
    assert "流量排查Agent" not in supervisor.subagents
    assert "recon_agent" in supervisor.runtime_tools
    assert "scan_agent" in supervisor.runtime_tools
    assert "verify_agent" not in supervisor.runtime_tools
    assert "traffic_agent" not in supervisor.runtime_tools

    assert "asset-recon" in skills
    assert "liuliang-audit" not in skills
    assert "vuln-verify" not in skills
    assert "quake_search" in tools
    assert "internet_asset_discovery" in tools
    assert "fscan_scan" in tools
    assert "traffic_pcap_profile" not in tools
    recon = agents["资产侦查Agent"]
    assert "internet_asset_discovery" in recon.tools
    assert "quake_search" not in recon.tools
    assert "hypothesis_open" in tools
    assert "evidence_summary" in tools
    for unused in (
        "evidence_list",
        "hypothesis_adjudicate",
        "candidate_submit",
        "adversarial_review",
    ):
        assert unused not in tools
