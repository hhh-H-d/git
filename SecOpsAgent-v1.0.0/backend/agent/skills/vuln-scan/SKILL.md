---
name: vuln-scan
description: >
  fscan 漏洞扫描技能（可选参考）。对目标执行扫描并汇总命中；不登记账本。
---

# 漏洞扫描 (Vulnerability Scan)

## 目标

使用本机 [fscan](https://github.com/shadow1ng/fscan/) 对目标做自动化检测，在回复中直接列出命中。

## 工作流程

1. 提取待扫 URL / IP 列表（仅授权范围）
2. 分批 `fscan_scan`（每批 10~20）
3. URL 用 Web 扫描路径；主机/网段用 `-h` 路径
4. 默认 `nobr=true`；需要全量 POC 时 `full=true`
5. 根据工具返回的 `findings` 整理报告
6. **不要**调用 `hypothesis_*` / `evidence_*` / scope 工具

## fscan 参数

| 参数 | 说明 |
|------|------|
| targets | 逗号分隔 URL 或 IP/CIDR |
| ports | 主机端口列表 |
| nobr | 默认禁用爆破 |
| full | 全量 POC |

## 注意事项

- 仅使用 fscan，不要调用 Quake / Afrog
- 可执行文件默认 `bin/fscan`；无命中属正常
