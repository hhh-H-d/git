"""任务级证据账本。"""

from __future__ import annotations

import threading
import uuid
from contextvars import ContextVar, Token
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

HypothesisStatus = Literal["open", "supported", "falsified", "confirmed", "rejected"]
EvidenceKind = Literal["observe", "support", "falsify", "blocker"]


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


@dataclass
class Hypothesis:
    id: str
    title: str
    vuln_type: str = ""
    entry: str = ""
    sink: str = ""
    claim: str = ""
    status: HypothesisStatus = "open"
    severity: str = ""
    location: str = ""


@dataclass
class Evidence:
    id: str
    hypothesis_id: str
    kind: EvidenceKind
    summary: str
    location: str = ""
    confidence: str = "medium"


@dataclass
class EvidenceLedger:
    hypotheses: dict[str, Hypothesis] = field(default_factory=dict)
    evidence: list[Evidence] = field(default_factory=list)
    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def open_hypothesis(
        self,
        *,
        title: str,
        vuln_type: str = "",
        entry: str = "",
        sink: str = "",
        claim: str = "",
        severity: str = "",
        location: str = "",
        hypothesis_id: str | None = None,
    ) -> Hypothesis:
        with self._lock:
            hid = hypothesis_id or _new_id("hyp")
            if hid in self.hypotheses:
                raise ValueError(f"hypothesis already exists: {hid}")
            hyp = Hypothesis(
                id=hid,
                title=title.strip() or "untitled",
                vuln_type=(vuln_type or "").strip(),
                entry=(entry or "").strip(),
                sink=(sink or "").strip(),
                claim=(claim or "").strip(),
                severity=(severity or "").strip(),
                location=(location or "").strip(),
            )
            self.hypotheses[hid] = hyp
            return hyp

    def list_hypotheses(self, *, status: str | None = None) -> list[Hypothesis]:
        with self._lock:
            items = list(self.hypotheses.values())
        if status:
            items = [h for h in items if h.status == status]
        return items

    def record_evidence(
        self,
        *,
        hypothesis_id: str,
        kind: EvidenceKind,
        summary: str,
        location: str = "",
        confidence: str = "medium",
    ) -> Evidence:
        with self._lock:
            if hypothesis_id not in self.hypotheses:
                raise ValueError(f"unknown hypothesis: {hypothesis_id}")
            item = Evidence(
                id=_new_id("ev"),
                hypothesis_id=hypothesis_id,
                kind=kind,
                summary=(summary or "").strip(),
                location=(location or "").strip(),
                confidence=(confidence or "medium").strip() or "medium",
            )
            self.evidence.append(item)
            hyp = self.hypotheses[hypothesis_id]
            if kind == "falsify" and hyp.status in {"open", "supported"}:
                hyp.status = "falsified"
            elif kind == "support" and hyp.status == "open":
                hyp.status = "supported"
            return item

    def summary(self) -> dict[str, Any]:
        with self._lock:
            by_status: dict[str, int] = {}
            for h in self.hypotheses.values():
                by_status[h.status] = by_status.get(h.status, 0) + 1

            def _exclusion_reason(hypothesis_id: str) -> str:
                for e in reversed(self.evidence):
                    if e.hypothesis_id != hypothesis_id:
                        continue
                    if e.kind in {"falsify", "blocker"} and e.summary.strip():
                        return e.summary.strip()
                return ""

            rejected = []
            for h in self.hypotheses.values():
                if h.status not in {"rejected", "falsified"}:
                    continue
                row = asdict(h)
                row["exclusion_reason"] = _exclusion_reason(h.id)
                rejected.append(row)

            return {
                "hypothesis_count": len(self.hypotheses),
                "evidence_count": len(self.evidence),
                "by_status": by_status,
                "active": [
                    asdict(h)
                    for h in self.hypotheses.values()
                    if h.status in {"open", "supported"}
                ],
                "confirmed": [
                    asdict(h) for h in self.hypotheses.values() if h.status == "confirmed"
                ],
                "rejected_or_falsified": rejected,
            }


_ledger: ContextVar[EvidenceLedger | None] = ContextVar("secops_evidence_ledger", default=None)


def get_ledger() -> EvidenceLedger:
    current = _ledger.get()
    if current is None:
        current = EvidenceLedger()
        _ledger.set(current)
    return current


def reset_ledger() -> Token:
    return _ledger.set(EvidenceLedger())


def clear_ledger(token: Token | None = None) -> None:
    if token is not None:
        _ledger.reset(token)
    else:
        _ledger.set(None)
