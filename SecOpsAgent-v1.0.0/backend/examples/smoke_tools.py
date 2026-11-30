#!/usr/bin/env python3
"""工具 smoke test（无需 LLM）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


def test_quake_syntax_help() -> None:
    from agent.tools.quake_tools import quake_syntax_help

    result = json.loads(quake_syntax_help.invoke({}))
    assert "examples" in result
    print("✓ quake_syntax_help")


def test_scope_tools() -> None:
    from agent.runtime.scope import reset_scope, clear_scope
    from agent.tools.scope_tools import scope_mark_discovered, scope_summary

    token = reset_scope()
    try:
        scope_mark_discovered.invoke({"target": "https://example.com", "source": "test"})
        summary = json.loads(scope_summary.invoke({}))
        assert summary["total"] >= 1
        print("✓ scope_tools")
    finally:
        clear_scope(token)


def test_evidence_tools() -> None:
    from agent.runtime.evidence import reset_ledger, clear_ledger
    from agent.tools.evidence_tools import hypothesis_open, evidence_summary

    token = reset_ledger()
    try:
        hypothesis_open.invoke(
            {
                "title": "测试发现",
                "vuln_type": "info-disclosure",
                "location": "https://example.com",
                "severity": "medium",
            }
        )
        summary = json.loads(evidence_summary.invoke({}))
        assert summary["hypothesis_count"] >= 1
        print("✓ evidence_tools")
    finally:
        clear_ledger(token)


def test_skills() -> None:
    from agent.tools.skill_loader import list_skills

    result = json.loads(list_skills.invoke({}))
    assert result["count"] >= 3
    print(f"✓ skills ({result['count']} registered)")


def main() -> int:
    print("SecOpsAgent smoke test\n")
    test_quake_syntax_help()
    test_scope_tools()
    test_evidence_tools()
    test_skills()
    print("\nAll smoke tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
