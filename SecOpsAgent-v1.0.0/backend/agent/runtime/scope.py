"""扫描覆盖账本：已发现 vs 已扫描目标。"""

from __future__ import annotations

import threading
from contextvars import ContextVar, Token
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

ScanStatus = Literal["discovered", "scanned", "skipped", "failed"]


@dataclass
class TargetRecord:
    target: str
    status: ScanStatus = "discovered"
    source: str = ""
    reason: str = ""


@dataclass
class ScopeLedger:
    targets: dict[str, TargetRecord] = field(default_factory=dict)
    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def _key(self, target: str) -> str:
        return (target or "").strip().lower()

    def mark_discovered(self, target: str, *, source: str = "quake") -> TargetRecord:
        key = self._key(target)
        with self._lock:
            rec = self.targets.get(key)
            if rec is None:
                rec = TargetRecord(target=target.strip(), status="discovered", source=source)
                self.targets[key] = rec
            return rec

    def mark_scanned(self, target: str, *, reason: str = "") -> TargetRecord:
        key = self._key(target)
        with self._lock:
            rec = self.targets.get(key) or TargetRecord(target=target.strip())
            rec.status = "scanned"
            if reason:
                rec.reason = reason
            self.targets[key] = rec
            return rec

    def mark_skipped(self, target: str, *, reason: str = "") -> TargetRecord:
        key = self._key(target)
        with self._lock:
            rec = self.targets.get(key) or TargetRecord(target=target.strip())
            rec.status = "skipped"
            rec.reason = reason
            self.targets[key] = rec
            return rec

    def summary(self) -> dict[str, Any]:
        with self._lock:
            by_status: dict[str, int] = {}
            for rec in self.targets.values():
                by_status[rec.status] = by_status.get(rec.status, 0) + 1
            return {
                "total": len(self.targets),
                "by_status": by_status,
                "targets": [asdict(r) for r in list(self.targets.values())[:100]],
                "truncated": len(self.targets) > 100,
            }


_scope: ContextVar[ScopeLedger | None] = ContextVar("secops_scope_ledger", default=None)


def get_scope() -> ScopeLedger:
    current = _scope.get()
    if current is None:
        current = ScopeLedger()
        _scope.set(current)
    return current


def reset_scope() -> Token:
    return _scope.set(ScopeLedger())


def clear_scope(token: Token | None = None) -> None:
    if token is not None:
        _scope.reset(token)
    else:
        _scope.set(None)
