"""IP 字符串规范化（资产库补零格式 → 标准展示）。"""

from __future__ import annotations

import re

_IPV4_DOTTED = re.compile(r"^(\d{1,3})(?:\.(\d{1,3})){3}$")


def normalize_dotted_ip(addr: str) -> str:
    """
    将资产库常见的网段补零 IP 转为标准格式。

    例：010.100.004.101 → 10.100.4.101
    非 IPv4 点分十进制则原样返回。
    """
    s = (addr or "").strip()
    if not s:
        return s
    if not _IPV4_DOTTED.match(s):
        return s
    parts = s.split(".")
    try:
        octets = [int(p) for p in parts]
    except ValueError:
        return s
    if any(o < 0 or o > 255 for o in octets):
        return s
    return ".".join(str(o) for o in octets)


def normalize_ip_fields(record: dict) -> dict:
    """浅拷贝记录，规范化常见 IP 字段用于对外展示。"""
    out = dict(record)
    for key in ("ip", "addr", "asset_ip", "host_ip", "inner_ip", "outer_ip"):
        val = out.get(key)
        if isinstance(val, str):
            out[key] = normalize_dotted_ip(val)
    ips = out.get("ips")
    if isinstance(ips, list):
        normalized_ips: list = []
        for item in ips:
            if isinstance(item, dict):
                copy = dict(item)
                if isinstance(copy.get("addr"), str):
                    copy["addr"] = normalize_dotted_ip(copy["addr"])
                normalized_ips.append(copy)
            elif isinstance(item, str):
                normalized_ips.append(normalize_dotted_ip(item))
            else:
                normalized_ips.append(item)
        out["ips"] = normalized_ips
    return out
