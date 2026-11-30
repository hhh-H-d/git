# Changelog

## [1.0.0] — 2026-09-09

SecOpsAgent 首个正式发布包（面向授权场景的网络安全运营智能体）。

### 功能
- 多智能体：网络安全运营经理 / 资产侦查 / 漏洞扫描
- 告警研判：运营经理挂载 MCP（如 XDR）查询告警、事件、资产
- 暴露面管理：`internet_asset_discovery`（Quake / Hunter / FOFA），仅授权域 `sctbc.net`
- 漏洞管理：本机 `fscan`（`fscan_scan` / `fscan_scan_file`）
- 系统设置：LLM、测绘凭据（掩码回读）、MCP；配置写入 SQLite
- 前端：浅色对话台、工具库、设置页；Vite `:5173` + FastAPI `:8000`

### 文档
- `docs/deploy.md` 部署与依赖环境
- `docs/学生作品/` 设计 / 开发 / 测试 / 总结 / 合规
- `docs/产品介绍/SecOpsAgent-产品介绍.pptx` 闭环产品介绍

### 移除 / 不再包含
- 流量排查 Agent / tshark 依赖
- 验证 Agent
- 内置 Quake MCP（改 HTTP 测绘 + 设置凭据）
- Afrog 扫描链路（迁移为 fscan）
- 环境变量存放模型与测绘密钥

### 发布包说明
- 源码包**不包含** `.venv`、`node_modules`、运行时 `data/*.db`、日志
- **包含** `bin/fscan`（文件名必须为 `fscan` / `fscan.exe`，勿使用带版本号文件名）
- **不包含** `docs/学生作品/`、`docs/产品介绍/`（课程文档不进入发布包）
- **不包含** 历史 `bin/afrog` 二进制
- 安装：`./scripts/deploy.sh all`，详见 `docs/deploy.md`
