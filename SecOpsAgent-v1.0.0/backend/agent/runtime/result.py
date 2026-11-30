"""结构化运营任务结果。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class OpsRunResult:
    report: str
    scope_summary: dict[str, Any]
    evidence_summary: dict[str, Any]
    warnings: tuple[str, ...] = ()
    succeeded: bool = True
