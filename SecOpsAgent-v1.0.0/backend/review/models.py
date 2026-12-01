"""交叉研判数据模型（Pydantic，带注释）。

字段设计便于后续前端按受众切换展示（分层解释能力另见 explainer）。
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Finding(BaseModel):
    """扫描智能体产出的一条发现（对齐 findings.json 结构）。"""

    index: int = Field(description="发现序号")
    severity: str = Field(description="严重等级：critical/high/medium/low/info")
    title: str = Field(description="发现标题")
    location: str = Field(default="", description="发现位置（URL / 主机 / 路径）")
    vuln_type: str = Field(default="", description="漏洞类型")
    poc: str = Field(default="", description="PoC 或命中证据")
    remediation: str = Field(default="", description="修复建议")
    verification: str = Field(default="scanner", description="来源标识，如 scanner")

    @classmethod
    def from_dict(cls, data: dict) -> "Finding":
        """从 findings.json 中的字典构造（宽容缺失字段）。"""
        return cls(
            index=int(data.get("index", 0)),
            severity=str(data.get("severity", "info")),
            title=str(data.get("title", "")),
            location=str(data.get("location", "")),
            vuln_type=str(data.get("vuln_type", "")),
            poc=str(data.get("poc", "")),
            remediation=str(data.get("remediation", "")),
            verification=str(data.get("verification", "scanner")),
        )


class ReviewJudgment(BaseModel):
    """复核智能体对单条发现的判断。"""

    accepted: bool = Field(description="复核是否认可该发现")
    challenge_points: list[str] = Field(
        default_factory=list, description="质疑点列表"
    )
    evidence: str = Field(default="", description="复核证据")
    confidence: float = Field(
        default=0.0, ge=0.0, le=1.0, description="复核置信度，取值 0~1"
    )


class ArbitrationStatus(str, Enum):
    """仲裁结果状态。"""

    ACCEPTED = "accepted"  # 采纳，进入正式报告
    SUSPICIOUS = "suspicious"  # 存疑/不采纳，不进入正式报告


class ArbitrationResult(BaseModel):
    """单条发现的仲裁结果（含完整研判链路，可追溯）。"""

    status: ArbitrationStatus = Field(description="仲裁结果状态")
    reason: str = Field(description="分歧原因（存疑时记录）")
    scan_conclusion: Finding = Field(description="扫描结论（原始发现）")
    review_judgment: ReviewJudgment = Field(description="复核质疑")
    rounds: list[ReviewJudgment] = Field(
        default_factory=list, description="多轮质疑链路（可扩展）"
    )


class ReviewRun(BaseModel):
    """一次交叉研判运行（针对一批发现）。"""

    id: str = Field(description="研判运行 ID")
    job_id: str | None = Field(default=None, description="关联的运营任务 ID")
    created_at: str = Field(default_factory=_now_iso, description="创建时间（ISO8601）")
    findings: list[Finding] = Field(description="输入发现列表")
    results: list[ArbitrationResult] = Field(description="逐条仲裁结果")
    accepted_count: int = Field(default=0, description="采纳数量")
    suspicious_count: int = Field(default=0, description="存疑/不采纳数量")


class ReviewTriggerRequest(BaseModel):
    """触发复核的请求体。"""

    findings: list[Finding] = Field(description="待复核的发现列表")
    job_id: str | None = Field(default=None, description="关联运营任务 ID（可选）")
    rounds: int = Field(
        default=1, ge=1, le=5, description="复核轮数（预留多轮质疑，当前默认 1）"
    )
