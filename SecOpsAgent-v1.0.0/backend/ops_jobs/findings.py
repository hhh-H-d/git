"""报告发现解析。"""

from __future__ import annotations

import json
import re
from typing import Any


_JSON_BLOCK_RE = re.compile(
    r"##\s*机器可读发现\s*\n```json\s*\n(.*?)\n```",
    re.DOTALL | re.IGNORECASE,
)


def parse_markdown_findings(report: str) -> dict[str, Any]:
    """从报告 Markdown 中提取机器可读 JSON 块。"""
    match = _JSON_BLOCK_RE.search(report or "")
    if not match:
        return {"findings": [], "excluded_findings": []}
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError:
        return {"findings": [], "excluded_findings": [], "parse_error": True}
    if not isinstance(data, dict):
        return {"findings": [], "excluded_findings": []}
    return {
        "findings": data.get("findings") or [],
        "excluded_findings": data.get("excluded_findings") or [],
    }


def save_report(report: str, output_path: str) -> str:
    """保存报告到文件。"""
    from pathlib import Path

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report, encoding="utf-8")
    return str(path)
