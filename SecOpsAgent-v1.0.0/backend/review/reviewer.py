"""复核智能体：复用 LLMService 对单条发现做结构化质疑。

不引入新的智能体角色定义，直接以「结构化 JSON 输出」驱动 LLM。
"""

from __future__ import annotations

import json
import re
from typing import Any

from review.models import Finding, ReviewJudgment

_SYSTEM_PROMPT = (
    "你是安全运营中的「复核智能体」。你负责对扫描器产出的每一条漏洞发现进行逐项质疑，"
    "判断其是否为真实、可信、可复现的漏洞，以降低误报。"
)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*\n?(.*?)```", re.DOTALL)


def _extract_json(text: str) -> dict[str, Any] | None:
    """从 LLM 回复中提取 JSON（优先匹配 ```json 代码块，其次整段）。"""
    if not text:
        return None
    match = _JSON_BLOCK_RE.search(text)
    candidate = match.group(1) if match else text
    candidate = candidate.strip()
    # 截取首个 { 到最后一个 }
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        data = json.loads(candidate[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _build_prompt(finding: Finding) -> str:
    return (
        "请对以下扫描发现进行复核，判断是否认可其为真实漏洞，并输出严格的 JSON（不要输出其他内容）。\n\n"
        f"发现序号: {finding.index}\n"
        f"严重度: {finding.severity}\n"
        f"标题: {finding.title}\n"
        f"位置: {finding.location}\n"
        f"漏洞类型: {finding.vuln_type}\n"
        f"PoC/证据: {finding.poc or '（无）'}\n"
        f"修复建议: {finding.remediation or '（无）'}\n\n"
        "输出 JSON 字段要求：\n"
        "{\n"
        '  "accepted": true/false,          // 是否认可该发现为真实漏洞\n'
        '  "challenge_points": ["..."],     // 质疑点列表，认可时可为空数组\n'
        '  "evidence": "...",               // 复核证据或判断依据\n'
        '  "confidence": 0.0                // 置信度，取值 0~1\n'
        "}"
    )


class Reviewer:
    """复核智能体实现。可替换 LLM 服务，便于单元测试注入。"""

    def __init__(self, llm_service: Any = None, llm: Any = None):
        from llm.service import LLMService

        self._llm_service = llm_service
        self._llm = llm

    def _chat_model(self) -> Any:
        if self._llm is not None:
            return self._llm
        svc = self._llm_service
        if svc is None:
            from llm.service import LLMService

            svc = LLMService()
        return svc.create_chat_model(temperature=0.1)

    def review(self, finding: Finding) -> ReviewJudgment:
        """对单条发现执行复核，返回结构化判断。

        若 LLM 返回无法解析的 JSON，则按「不认可」兜底并记录原因，避免误采纳。
        """
        llm = self._chat_model()
        try:
            reply = llm.invoke(
                [
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": _build_prompt(finding)},
                ]
            )
        except Exception as exc:  # noqa: BLE001
            return ReviewJudgment(
                accepted=False,
                challenge_points=["复核调用失败"],
                evidence=f"复核异常：{exc}",
                confidence=0.0,
            )

        content = getattr(reply, "content", "")
        if isinstance(content, list):
            content = "".join(
                b.get("text", "") if isinstance(b, dict) else str(b) for b in content
            )
        data = _extract_json(str(content))
        if data is None:
            return ReviewJudgment(
                accepted=False,
                challenge_points=["复核输出无法解析"],
                evidence=str(content)[:500],
                confidence=0.0,
            )

        return self._parse_judgment(data, str(content))

    def _parse_judgment(self, data: dict[str, Any], raw: str) -> ReviewJudgment:
        accepted = bool(data.get("accepted", False))
        challenge_points = data.get("challenge_points") or []
        if not isinstance(challenge_points, list):
            challenge_points = [str(challenge_points)]
        confidence = data.get("confidence", 0.0)
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.0
        confidence = max(0.0, min(1.0, confidence))
        return ReviewJudgment(
            accepted=accepted,
            challenge_points=[str(c) for c in challenge_points],
            evidence=str(data.get("evidence", "") or ""),
            confidence=confidence,
        )
