"""证据账本工具。"""

from __future__ import annotations

import json

from langchain.tools import tool

from agent.runtime.evidence import get_ledger
from agent.tools.registry import register_tool


def _dumps(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


@register_tool("hypothesis_open")
@tool("hypothesis_open")
def hypothesis_open(
    title: str,
    vuln_type: str = "",
    entry: str = "",
    sink: str = "",
    claim: str = "",
    severity: str = "",
    location: str = "",
) -> str:
    """登记一条扫描发现。

    Args:
        title: 发现短标题。
        vuln_type: 漏洞类型。
        entry: 入口/攻击面。
        sink: 影响点。
        claim: 一句话主张。
        severity: 严重度 critical/high/medium/low/info。
        location: 目标 URL 或 IP:port。
    """
    try:
        hyp = get_ledger().open_hypothesis(
            title=title,
            vuln_type=vuln_type,
            entry=entry,
            sink=sink,
            claim=claim,
            severity=severity,
            location=location,
        )
    except ValueError as exc:
        return _dumps({"ok": False, "error": str(exc)})
    return _dumps({"ok": True, "hypothesis": hyp})


@register_tool("hypothesis_list")
@tool("hypothesis_list")
def hypothesis_list(status: str = "") -> str:
    """列出账本中的发现，可按 status 过滤。"""
    items = get_ledger().list_hypotheses(status=status.strip() or None)
    return _dumps({"count": len(items), "hypotheses": items})


@register_tool("evidence_record")
@tool("evidence_record")
def evidence_record(
    hypothesis_id: str,
    kind: str,
    summary: str,
    location: str = "",
    confidence: str = "medium",
) -> str:
    """为指定发现写入证据。"""
    try:
        item = get_ledger().record_evidence(
            hypothesis_id=hypothesis_id,
            kind=kind,  # type: ignore[arg-type]
            summary=summary,
            location=location,
            confidence=confidence,
        )
    except ValueError as exc:
        return _dumps({"ok": False, "error": str(exc)})
    return _dumps({"ok": True, "evidence": item})


@register_tool("evidence_summary")
@tool("evidence_summary")
def evidence_summary() -> str:
    """返回账本摘要，供编排 Agent 汇总报告。"""
    return _dumps(get_ledger().summary())


EVIDENCE_TOOLS = [
    hypothesis_open,
    hypothesis_list,
    evidence_record,
    evidence_summary,
]
