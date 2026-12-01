"""仲裁规则（纯函数，无 LLM 依赖，重点单元测试对象）。

规则：
- 扫描方认可 且 复核方认可 → 采纳（accepted）
- 任一方不认可 → 存疑/不采纳（suspicious），记录分歧原因
"""

from __future__ import annotations

from review.models import (
    ArbitrationResult,
    ArbitrationStatus,
    Finding,
    ReviewJudgment,
)


def arbitrate(
    finding: Finding,
    review: ReviewJudgment,
    *,
    scan_accepted: bool = True,
    rounds: list[ReviewJudgment] | None = None,
) -> ArbitrationResult:
    """根据扫描结论与复核判断做出仲裁。

    Args:
        finding: 扫描智能体产出的发现（即扫描方结论）。
        review: 复核智能体的判断。
        scan_accepted: 扫描方是否认可（默认 True，因扫描方产出该发现即视为认可）。
        rounds: 多轮质疑链路（可选）。

    Returns:
        仲裁结果，包含完整研判链路。
    """
    review_rounds = list(rounds or [])
    if review_rounds and review_rounds[-1] is not review:
        review_rounds = [*review_rounds, review]
    elif not review_rounds:
        review_rounds = [review]

    if scan_accepted and review.accepted:
        status = ArbitrationStatus.ACCEPTED
        reason = "扫描方与复核方均认可，采纳进入正式报告。"
    else:
        status = ArbitrationStatus.SUSPICIOUS
        parts: list[str] = []
        if not scan_accepted:
            parts.append("扫描方不认可该发现")
        if not review.accepted:
            challenges = "；".join(review.challenge_points) or "未提供具体质疑点"
            parts.append(f"复核方不认可（质疑点：{challenges}）")
        reason = "；".join(parts) + "。"

    return ArbitrationResult(
        status=status,
        reason=reason,
        scan_conclusion=finding,
        review_judgment=review,
        rounds=review_rounds,
    )
