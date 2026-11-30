"""fscan 漏洞/资产扫描 LangChain 工具。

对齐官方用法：https://github.com/shadow1ng/fscan/

Agent 推荐：
  fscan -u https://example.com -silent -nobr -o result.json -f json
  fscan -uf urls.txt -silent -nobr -o result.json -f json
  fscan -h 10.0.0.1 -silent -nobr -p 80,443 -o result.json -f json
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from langchain.tools import tool

from agent.config import get_settings
from agent.tools.registry import register_tool
from agent.tools.workspace import get_workspace

_MAX_TARGET_ARG_CHARS = 8_000
_URL_RE = re.compile(r"^https?://", re.I)
_DEFAULT_PORTS = "21,22,80,443,445,3306,3389,6379,8080,8443"
_DEFAULT_THREADS = 200


def _dumps(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


def _is_url(value: str) -> bool:
    return bool(_URL_RE.match((value or "").strip()))


def _split_targets(raw: list[str]) -> tuple[list[str], list[str]]:
    urls: list[str] = []
    hosts: list[str] = []
    for item in raw:
        t = item.strip()
        if not t:
            continue
        if _is_url(t):
            urls.append(t)
            continue
        # host:port or bare host / CIDR
        hosts.append(t)
    return urls, hosts


def _normalize_finding(item: dict[str, Any]) -> dict[str, Any]:
    """把 fscan NDJSON / JSON 记录规范为统一 findings。"""
    details = item.get("details") if isinstance(item.get("details"), dict) else {}
    vuln = (
        item.get("vulnerability")
        or details.get("vulnerability")
        or item.get("status")
        or details.get("status")
        or "finding"
    )
    host = str(item.get("host") or details.get("host") or "")
    port = item.get("port") if item.get("port") is not None else details.get("port")
    url = str(item.get("url") or details.get("url") or "")
    if not url and host:
        url = f"{host}:{port}" if port else host
    service = str(item.get("service") or details.get("service") or details.get("plugin") or item.get("plugin") or "")
    username = item.get("username") or details.get("username") or ""
    password = item.get("password") or details.get("password") or ""
    detail_parts = [
        str(item.get("status") or ""),
        f"{username}:{password}" if username or password else "",
        str(item.get("banner") or details.get("banner") or ""),
        str(item.get("title") or details.get("title") or ""),
    ]
    detail = " | ".join(p for p in detail_parts if p)
    return {
        "name": str(vuln),
        "url": url,
        "host": host,
        "port": port,
        "service": service,
        "severity": "high" if item.get("type") == "VULN" or details.get("type") == "VULN" else "info",
        "detail": detail,
        "username": username,
        "password": password,
        "plugin": item.get("plugin") or details.get("plugin") or "",
        "evidence": item,
    }


def _iter_json_records(text: str) -> list[dict[str, Any]]:
    text = (text or "").strip()
    if not text:
        return []
    # NDJSON
    records: list[dict[str, Any]] = []
    if "\n" in text and not text.lstrip().startswith("{"):
        pass
    # Try whole JSON first
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict):
        for key in ("vulns", "vulnerabilities", "results", "services", "hosts", "ports"):
            block = data.get(key)
            if isinstance(block, list):
                records.extend(x for x in block if isinstance(x, dict))
        if data.get("type"):
            records.append(data)
        return records
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            records.append(obj)
    return records


def _parse_fscan_output(output_file: Path, raw_stdout: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    records: list[dict[str, Any]] = []
    summary: dict[str, Any] = {}

    if output_file.exists() and output_file.stat().st_size > 0:
        try:
            blob = json.loads(output_file.read_text(encoding="utf-8", errors="replace"))
            if isinstance(blob, dict):
                summary = blob.get("summary") if isinstance(blob.get("summary"), dict) else {}
                records.extend(_iter_json_records(json.dumps(blob, ensure_ascii=False)))
        except json.JSONDecodeError:
            records.extend(_iter_json_records(output_file.read_text(encoding="utf-8", errors="replace")))

    records.extend(_iter_json_records(raw_stdout))

    # 去重：优先保留 VULN
    findings: list[dict[str, Any]] = []
    seen: set[str] = set()
    ordered = sorted(
        records,
        key=lambda r: 0 if str(r.get("type") or "").upper() == "VULN" else 1,
    )
    for item in ordered:
        typ = str(item.get("type") or "").upper()
        details = item.get("details") if isinstance(item.get("details"), dict) else {}
        if not typ and isinstance(details.get("type"), str):
            typ = str(details["type"]).upper()
        status = str(item.get("status") or details.get("status") or "")
        is_vulnish = (
            typ == "VULN"
            or "vulnerability" in item
            or "username" in item
            or "weak" in status.lower()
            or "unauth" in status.lower()
            or "MS17" in status
        )
        if not is_vulnish:
            continue
        finding = _normalize_finding(item)
        key = f"{finding['name']}|{finding['url']}|{finding.get('username')}|{finding.get('password')}"
        if key in seen:
            continue
        seen.add(key)
        findings.append(finding)
    return findings, summary


def _build_cmd(
    *,
    fscan_path: str,
    urls: list[str],
    hosts: list[str],
    out_dir: Path,
    output_file: Path,
    ports: str,
    mode: str,
    threads: int,
    nobr: bool,
    full: bool,
    gt: int,
) -> tuple[list[str], str]:
    cmd = [
        fscan_path,
        "-silent",
        "-nocolor",
        "-nopg",
        "-o",
        str(output_file),
        "-f",
        "json",
        "-lang",
        "zh",
    ]
    if nobr:
        cmd.append("-nobr")
    if full:
        cmd.append("-full")
    if gt > 0:
        cmd.extend(["-gt", str(gt)])
    t = max(1, int(threads or _DEFAULT_THREADS))
    cmd.extend(["-t", str(t)])

    target_mode = "none"
    if urls and not hosts:
        joined = ",".join(urls)
        if len(urls) == 1 and len(joined) <= _MAX_TARGET_ARG_CHARS:
            cmd.extend(["-u", urls[0]])
            target_mode = "u"
        else:
            url_file = out_dir / "urls.txt"
            url_file.write_text("\n".join(urls), encoding="utf-8")
            cmd.extend(["-uf", str(url_file)])
            target_mode = "uf"
    elif hosts and not urls:
        joined = ",".join(hosts)
        if len(hosts) == 1 and len(joined) <= _MAX_TARGET_ARG_CHARS and "/" not in hosts[0]:
            # 单主机可直接 -h；多主机或网段也可用 -h（fscan 支持逗号/CIDR）
            cmd.extend(["-h", hosts[0]])
            target_mode = "h"
        elif len(joined) <= _MAX_TARGET_ARG_CHARS and all("/" not in h and "-" not in h.split(":")[0] for h in hosts):
            cmd.extend(["-h", joined])
            target_mode = "h"
        else:
            host_file = out_dir / "hosts.txt"
            host_file.write_text("\n".join(hosts), encoding="utf-8")
            cmd.extend(["-hf", str(host_file)])
            target_mode = "hf"
        p = (ports or "").strip() or _DEFAULT_PORTS
        cmd.extend(["-p", p])
        m = (mode or "all").strip() or "all"
        if m and m != "all":
            cmd.extend(["-m", m])
    else:
        # 混合目标：URL 优先 -uf；额外 host 写入旁路文件（单次 CLI 不能同时 -uf/-hf）
        url_file = out_dir / "urls.txt"
        url_file.write_text("\n".join(urls), encoding="utf-8")
        cmd.extend(["-uf", str(url_file)])
        target_mode = "uf"
        if hosts:
            (out_dir / "hosts_extra.txt").write_text("\n".join(hosts), encoding="utf-8")
            target_mode = "uf+hosts_extra"

    return cmd, target_mode


def _run_fscan(
    targets: list[str],
    *,
    ports: str = _DEFAULT_PORTS,
    mode: str = "all",
    threads: int = _DEFAULT_THREADS,
    nobr: bool = True,
    full: bool = False,
) -> dict[str, Any]:
    cfg = get_settings()
    fscan_path = str(cfg.resolved_fscan_path)
    ws = get_workspace()
    out_dir = ws.root / "fscan"
    out_dir.mkdir(parents=True, exist_ok=True)
    output_file = out_dir / "result.json"
    if output_file.exists():
        output_file.unlink()

    urls, hosts = _split_targets(targets)
    if not urls and not hosts:
        return {"ok": False, "error": "targets 不能为空"}

    cmd, target_mode = _build_cmd(
        fscan_path=fscan_path,
        urls=urls,
        hosts=hosts,
        out_dir=out_dir,
        output_file=output_file,
        ports=ports,
        mode=mode,
        threads=threads,
        nobr=nobr,
        full=full,
        gt=int(cfg.fscan_timeout or 600),
    )

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=cfg.fscan_timeout,
            check=False,
            cwd=str(out_dir),
        )
    except FileNotFoundError:
        return {
            "ok": False,
            "error": (
                f"未找到 fscan 可执行文件: {fscan_path}。"
                "请将二进制放到项目相对路径 bin/fscan"
                "（Windows 可用 bin/fscan.exe），见 https://github.com/shadow1ng/fscan/"
            ),
            "command": cmd,
            "target_mode": target_mode,
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "error": f"fscan 扫描超时 ({cfg.fscan_timeout}s)",
            "command": cmd,
            "target_mode": target_mode,
        }

    stderr = (proc.stderr or "").strip()
    stdout = (proc.stdout or "").strip()
    findings, summary = _parse_fscan_output(output_file, stdout)
    ok = proc.returncode == 0
    err = ""
    if not ok:
        err = stderr or stdout or f"fscan 退出码 {proc.returncode}"

    return {
        "ok": ok,
        "returncode": proc.returncode,
        "scanner": "fscan",
        "target_count": len(targets),
        "url_count": len(urls),
        "host_count": len(hosts),
        "target_mode": target_mode,
        "finding_count": len(findings),
        "findings": findings[:80],
        "truncated": len(findings) > 80,
        "total_findings": len(findings),
        "summary": summary,
        "output_file": str(output_file) if output_file.exists() else "",
        "command": cmd,
        "error": err,
        "stderr": stderr[:800],
    }


@register_tool("fscan_scan")
@tool("fscan_scan")
def fscan_scan(
    targets: str,
    ports: str = _DEFAULT_PORTS,
    mode: str = "all",
    threads: int = _DEFAULT_THREADS,
    nobr: bool = True,
    full: bool = False,
) -> str:
    """使用本机 bin/fscan 扫描（对齐 shadow1ng/fscan）。

    Args:
        targets: 逗号/换行分隔。URL（http/https）走 -u/-uf；IP/域名/CIDR 走 -h/-hf。
        ports: 主机扫描端口（-p），URL 模式可忽略。
        mode: 主机扫描模式（-m），默认 all；可选 icmp / 插件名。
        threads: 端口扫描线程（-t），默认 200。
        nobr: 默认 True，禁用弱口令爆破（校园网更安全）。
        full: True 时启用全量 POC（-full）。
    """
    raw = [t.strip() for t in targets.replace("\n", ",").split(",") if t.strip()]
    if not raw:
        return _dumps({"ok": False, "error": "targets 不能为空"})
    if len(raw) > 100:
        raw = raw[:100]
    return _dumps(
        _run_fscan(
            raw,
            ports=ports,
            mode=mode,
            threads=threads,
            nobr=nobr,
            full=full,
        )
    )


@register_tool("fscan_scan_file")
@tool("fscan_scan_file")
def fscan_scan_file(
    relpath: str,
    ports: str = _DEFAULT_PORTS,
    mode: str = "all",
    threads: int = _DEFAULT_THREADS,
    nobr: bool = True,
    full: bool = False,
) -> str:
    """从工作区文件读取目标并用 fscan 扫描（每行一个 URL/IP/CIDR）。"""
    ws = get_workspace()
    try:
        path = ws.resolve(relpath)
    except ValueError as exc:
        return _dumps({"ok": False, "error": str(exc)})
    if not path.is_file():
        return _dumps({"ok": False, "error": f"文件不存在: {relpath}"})
    lines = [
        ln.strip()
        for ln in path.read_text(encoding="utf-8", errors="replace").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    if not lines:
        return _dumps({"ok": False, "error": "目标文件为空"})
    return _dumps(
        _run_fscan(
            lines[:100],
            ports=ports,
            mode=mode,
            threads=threads,
            nobr=nobr,
            full=full,
        )
    )


FSCAN_TOOLS = [fscan_scan, fscan_scan_file]
