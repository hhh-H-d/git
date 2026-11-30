"""Quake DSL 高级字段与授权域名范围拦截测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import pytest

from agent.tools.quake_query_guard import (
    QuakePremiumQueryError,
    QuakeScopeError,
    detect_premium_fields,
    validate_quake_query,
)


def test_detect_owner_and_icp() -> None:
    assert "owner" in detect_premium_fields("owner:\"四川工商职业技术学院\"")
    assert "icp_keywords" in detect_premium_fields("icp_keywords:\"test\"")


def test_allow_sctbc_net_query() -> None:
    for q in (
        "domain:\"sctbc.net\"",
        "domain:*.sctbc.net",
        "domain:\"www.sctbc.net\" AND service:\"http\"",
        "port:443 AND domain:\"sctbc.net\"",
        "cert:\"sctbc.net\"",
    ):
        assert detect_premium_fields(q) == []
        validate_quake_query(q)


def test_reject_edu_cn_and_other_domains() -> None:
    with pytest.raises(QuakeScopeError, match="超出授权"):
        validate_quake_query("domain:\"sctbc.edu.cn\"")
    with pytest.raises(QuakeScopeError, match="超出授权"):
        validate_quake_query("domain:\"example.com\"")
    with pytest.raises(QuakeScopeError, match="超出授权"):
        validate_quake_query("domain:\"sctbc.net\" OR domain:\"sctbc.edu.cn\"")


def test_reject_unscoped_ip_port() -> None:
    with pytest.raises(QuakeScopeError, match="必须通过 domain"):
        validate_quake_query("port:443")
    with pytest.raises(QuakeScopeError, match="必须通过 domain"):
        validate_quake_query("ip:\"1.1.1.1\"")


def test_validate_raises_premium() -> None:
    with pytest.raises(QuakePremiumQueryError, match="owner"):
        validate_quake_query("owner:\"x\" AND domain:\"sctbc.net\"")
