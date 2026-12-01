"""交叉研判能力单元测试：仲裁规则、模型、存储往返。"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from review.arbitrator import arbitrate
from review.models import (
    ArbitrationStatus,
    Finding,
    ReviewJudgment,
    ReviewRun,
)
from review.store import FileReviewStore


def _finding() -> Finding:
    return Finding(
        index=1,
        severity="high",
        title="SQL 注入",
        location="https://example.com/login",
        vuln_type="sqli",
        poc="' OR 1=1 --",
        remediation="参数化查询",
    )


def _accepted() -> ReviewJudgment:
    return ReviewJudgment(accepted=True, challenge_points=[], evidence="命中成立", confidence=0.9)


def _rejected() -> ReviewJudgment:
    return ReviewJudgment(
        accepted=False,
        challenge_points=["PoC 无法复现", "目标非授权范围"],
        evidence="复测未命中",
        confidence=0.2,
    )


# ---- 仲裁规则 ----

def test_arbitrate_both_accepted() -> None:
    result = arbitrate(_finding(), _accepted())
    assert result.status is ArbitrationStatus.ACCEPTED
    assert "认可" in result.reason
    assert len(result.rounds) == 1


def test_arbitrate_review_rejected() -> None:
    result = arbitrate(_finding(), _rejected())
    assert result.status is ArbitrationStatus.SUSPICIOUS
    assert "复核方不认可" in result.reason
    assert "PoC 无法复现" in result.reason


def test_arbitrate_scan_rejected() -> None:
    result = arbitrate(_finding(), _accepted(), scan_accepted=False)
    assert result.status is ArbitrationStatus.SUSPICIOUS
    assert "扫描方不认可" in result.reason


def test_arbitrate_rounds_chain() -> None:
    first = _rejected()
    second = _accepted()
    result = arbitrate(_finding(), second, rounds=[first])
    assert result.status is ArbitrationStatus.ACCEPTED
    assert result.rounds == [first, second]


# ---- 模型 ----

def test_finding_from_dict() -> None:
    f = Finding.from_dict(
        {"index": 3, "severity": "high", "title": "x", "poc": "p", "extra": "ignored"}
    )
    assert f.index == 3
    assert f.severity == "high"
    assert f.poc == "p"
    assert f.verification == "scanner"


def test_review_judgment_confidence_bounds() -> None:
    # 边界合法取值
    assert ReviewJudgment(accepted=True, confidence=1.0).confidence == 1.0
    assert ReviewJudgment(accepted=False, confidence=0.0).confidence == 0.0
    # 超出范围应被 Pydantic 拒绝
    import pytest

    with pytest.raises(Exception):
        ReviewJudgment(accepted=True, confidence=5.0)


# ---- 存储往返 ----

def test_file_store_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        store = FileReviewStore(Path(tmp))
        run = ReviewRun(
            id="r123",
            findings=[_finding()],
            results=[arbitrate(_finding(), _accepted())],
            accepted_count=1,
            suspicious_count=0,
        )
        store.save(run)
        loaded = store.load("r123")
        assert loaded is not None
        assert loaded.id == "r123"
        assert loaded.accepted_count == 1
        assert loaded.results[0].status is ArbitrationStatus.ACCEPTED


def test_file_store_missing() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        store = FileReviewStore(Path(tmp))
        assert store.load("nope") is None
