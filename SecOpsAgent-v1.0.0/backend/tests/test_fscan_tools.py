"""fscan 工具测试。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from agent.tools import fscan_tools


def test_split_targets() -> None:
    urls, hosts = fscan_tools._split_targets(
        ["https://a.sctbc.net", "10.0.0.1", "http://b.sctbc.net/x"]
    )
    assert urls == ["https://a.sctbc.net", "http://b.sctbc.net/x"]
    assert hosts == ["10.0.0.1"]


def test_run_fscan_url_mode(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        "agent.tools.fscan_tools.get_settings",
        lambda: SimpleNamespace(
            resolved_fscan_path=str(tmp_path / "fscan"),
            fscan_timeout=30,
        ),
    )
    ws = SimpleNamespace(root=tmp_path / "ws")
    ws.root.mkdir()
    monkeypatch.setattr("agent.tools.fscan_tools.get_workspace", lambda: ws)

    captured: dict = {}

    def fake_run(cmd, **kwargs):  # noqa: ANN003
        captured["cmd"] = cmd
        out = Path(cmd[cmd.index("-o") + 1])
        out.write_text(
            json.dumps(
                {
                    "summary": {"total_vulns": 1},
                    "vulns": [
                        {
                            "type": "VULN",
                            "host": "a.sctbc.net",
                            "port": 443,
                            "vulnerability": "demo-vuln",
                            "url": "https://a.sctbc.net",
                            "plugin": "webpoc",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("agent.tools.fscan_tools.subprocess.run", fake_run)
    result = fscan_tools._run_fscan(["https://a.sctbc.net"], nobr=True)
    assert result["ok"] is True
    assert "-u" in result["command"]
    assert "-silent" in result["command"]
    assert "-nobr" in result["command"]
    assert result["finding_count"] == 1
    assert result["findings"][0]["name"] == "demo-vuln"


def test_run_fscan_host_file_for_many(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        "agent.tools.fscan_tools.get_settings",
        lambda: SimpleNamespace(
            resolved_fscan_path=str(tmp_path / "fscan"),
            fscan_timeout=30,
        ),
    )
    ws = SimpleNamespace(root=tmp_path / "ws")
    ws.root.mkdir()
    monkeypatch.setattr("agent.tools.fscan_tools.get_workspace", lambda: ws)

    def fake_run(cmd, **kwargs):  # noqa: ANN003
        assert "-hf" in cmd
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("agent.tools.fscan_tools.subprocess.run", fake_run)
    hosts = [f"10.0.0.{i}" for i in range(1, 40)]
    # force file mode by making joined string long with CIDR mixed
    result = fscan_tools._run_fscan(["10.0.0.0/24", *hosts[:5]])
    assert result["ok"] is True
    assert result["target_mode"] == "hf"


def test_parse_ndjson_vulns(tmp_path) -> None:
    path = tmp_path / "r.json"
    path.write_text("{}", encoding="utf-8")
    stdout = "\n".join(
        [
            json.dumps(
                {
                    "type": "VULN",
                    "host": "1.1.1.1",
                    "port": 22,
                    "vulnerability": "weak_credential",
                    "username": "root",
                    "password": "123456",
                    "plugin": "ssh",
                }
            ),
            json.dumps(
                {
                    "type": "SERVICE",
                    "host": "1.1.1.1",
                    "port": 80,
                    "url": "http://1.1.1.1",
                    "plugin": "webtitle",
                }
            ),
        ]
    )
    findings, _ = fscan_tools._parse_fscan_output(path, stdout)
    assert len(findings) == 1
    assert findings[0]["username"] == "root"
