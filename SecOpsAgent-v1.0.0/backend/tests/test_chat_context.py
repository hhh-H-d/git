"""会话上下文组装测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from langchain_core.messages import AIMessage, HumanMessage

from agent.runtime.chat_context import build_chat_messages


def test_build_chat_messages_with_history() -> None:
    msgs = build_chat_messages(
        "第三条",
        [
            {"role": "user", "content": "第一条"},
            {"role": "assistant", "content": "回复一"},
            {"role": "user", "content": "第二条"},
        ],
    )
    assert len(msgs) == 4
    assert isinstance(msgs[0], HumanMessage)
    assert msgs[0].content == "第一条"
    assert isinstance(msgs[1], AIMessage)
    assert msgs[1].content == "回复一"
    assert msgs[-1].content == "第三条"
