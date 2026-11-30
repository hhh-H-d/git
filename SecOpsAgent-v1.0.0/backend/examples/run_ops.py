#!/usr/bin/env python3
"""SecOpsAgent CLI 入口。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from config.env_migrate import migrate_env_to_database
from db.database import init_db
from db.paths import ensure_data_dirs

ensure_data_dirs()
init_db()
migrate_env_to_database()


def main() -> int:
    parser = argparse.ArgumentParser(description="SecOpsAgent 网络安全运营 Agent")
    parser.add_argument("request", help="运营任务描述，如：对 example.com 做资产测绘与漏洞扫描")
    parser.add_argument(
        "--workspace",
        default="/tmp/secops-workspace",
        help="工作区路径（扫描产物、报告）",
    )
    parser.add_argument("--label", default="secops-target", help="目标标识")
    parser.add_argument("--output", default="", help="报告输出目录（可选）")
    parser.add_argument(
        "--agent",
        default="网络安全运营经理",
        help="Agent ID（对应 agents/*.md 文件名）",
    )
    args = parser.parse_args()

    from agent.service import run_ops_structured
    from ops_jobs.report import build_report_summary, persist_ops_report

    print(f"[SecOpsAgent] 启动运营任务: {args.request}")
    result = run_ops_structured(
        args.workspace,
        args.request,
        agent_id=args.agent,
        scope_label=args.label,
    )

    print("\n" + "=" * 60)
    print(result.report)
    print("=" * 60)

    summary = build_report_summary(
        result.report,
        scope_summary=result.scope_summary,
        evidence_summary=result.evidence_summary,
    )
    print(f"\n[摘要] 确认发现: {summary['finding_count']}, 排除误报: {summary['excluded_count']}")
    print(f"[覆盖] {result.scope_summary.get('by_status', {})}")

    if args.output:
        paths = persist_ops_report(result.report, args.output)
        print(f"[报告] 已保存: {paths['report']}")
        print(f"[发现] 已保存: {paths['findings']}")

    return 0 if result.succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
