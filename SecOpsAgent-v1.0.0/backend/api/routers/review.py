"""交叉研判 RESTful 接口。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from review.models import ReviewRun, ReviewTriggerRequest
from review.service import get_review_service

router = APIRouter(prefix="/review", tags=["review"])


@router.post("/trigger", response_model=ReviewRun)
def trigger_review(body: ReviewTriggerRequest):
    """触发复核：对传入发现逐项质疑并仲裁，返回研判结果。"""
    svc = get_review_service()
    return svc.review_findings(
        body.findings,
        job_id=body.job_id,
        rounds=body.rounds,
    )


@router.get("/{review_id}", response_model=ReviewRun)
def get_review(review_id: str):
    """获取一次研判结果。"""
    svc = get_review_service()
    run = svc.load(review_id)
    if run is None:
        raise HTTPException(404, f"未找到研判结果: {review_id}")
    return run
