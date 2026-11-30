"""协作式任务取消。"""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Callable

CancelCheck = Callable[[], bool]

_cancel_check: ContextVar[CancelCheck | None] = ContextVar("secops_cancel_check", default=None)


class JobCancelled(Exception):
    """用户请求取消。"""


def set_cancel_check(check: CancelCheck | None) -> Token:
    return _cancel_check.set(check)


def reset_cancel_check(token: Token) -> None:
    _cancel_check.reset(token)


def raise_if_cancelled() -> None:
    check = _cancel_check.get()
    if check and check():
        raise JobCancelled("任务已取消")
