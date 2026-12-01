"""报告生成辅助。"""

from __future__ import annotations

from typing import Any

from ops_jobs.findings import parse_markdown_findings, save_report


def build_report_summary(
    report: str,
    *,
    scope_summary: dict[str, Any] | None = None,
    evidence_summary: dict[str, Any] | None = None,
    findings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    parsed = findings if findings is not None else parse_markdown_findings(report)
    by_severity: dict[str, int] = {}
    for item in parsed.get("findings") or []:
        sev = str(item.get("severity", "unknown")).lower()
        by_severity[sev] = by_severity.get(sev, 0) + 1
    return {
        "finding_count": len(parsed.get("findings") or []),
        "excluded_count": len(parsed.get("excluded_findings") or []),
        "by_severity": by_severity,
        "scope": scope_summary or {},
        "evidence": evidence_summary or {},
    }


def persist_ops_report(
    report: str,
    output_dir: str,
    job_id: str = "latest",
) -> dict[str, str]:
    """持久化 Markdown 报告与解析后的 JSON。"""
    import json
    from pathlib import Path

    base = Path(output_dir)
    base.mkdir(parents=True, exist_ok=True)
    md_path = base / f"{job_id}_report.md"
    json_path = base / f"{job_id}_findings.json"
    save_report(report, str(md_path))
    parsed = parse_markdown_findings(report)
    json_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"report": str(md_path), "findings": str(json_path)}
