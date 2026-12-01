"""交叉研判编排：逐条复核 → 仲裁 → 汇总 → 持久化。"""

from __future__ import annotations

from review.arbitrator import arbitrate
from review.models import (
    ArbitrationResult,
    ArbitrationStatus,
    Finding,
    ReviewRun,
)
from review.reviewer import Reviewer
from review.store import FileReviewStore, ReviewStore, new_review_id


class ReviewService:
    """交叉研判服务。同步阻塞式执行。"""

    def __init__(
        self,
        reviewer: Reviewer | None = None,
        store: ReviewStore | None = None,
    ):
        self.reviewer = reviewer or Reviewer()
        self.store = store or FileReviewStore()

    def review_findings(
        self,
        findings: list[Finding],
        *,
        job_id: str | None = None,
        rounds: int = 1,
    ) -> ReviewRun:
        """对一批发现逐条复核并仲裁。

        Args:
            findings: 扫描产出发现列表。
            job_id: 关联运营任务 ID（可选）。
            rounds: 复核轮数（预留，当前按单轮执行）。

        Returns:
            研判运行结果（含逐条仲裁与采纳/存疑统计）。
        """
        results: list[ArbitrationResult] = []
        for finding in findings:
            judgment = self.reviewer.review(finding)
            results.append(arbitrate(finding, judgment))

        accepted = [r for r in results if r.status is ArbitrationStatus.ACCEPTED]
        suspicious = [r for r in results if r.status is ArbitrationStatus.SUSPICIOUS]

        run = ReviewRun(
            id=new_review_id(),
            job_id=job_id,
            findings=findings,
            results=results,
            accepted_count=len(accepted),
            suspicious_count=len(suspicious),
        )
        self.store.save(run)
        return run

    def load(self, review_id: str) -> ReviewRun | None:
        return self.store.load(review_id)

    def accepted_findings(self, run: ReviewRun) -> list[Finding]:
        """返回采纳的发现（进入正式报告）。"""
        return [r.scan_conclusion for r in run.results if r.status is ArbitrationStatus.ACCEPTED]

    def suspicious_findings(self, run: ReviewRun) -> list[ArbitrationResult]:
        """返回存疑/不采纳的仲裁结果（记录分歧原因）。"""
        return [r for r in run.results if r.status is ArbitrationStatus.SUSPICIOUS]


_service: ReviewService | None = None


def get_review_service() -> ReviewService:
    global _service
    if _service is None:
        _service = ReviewService()
    return _service
