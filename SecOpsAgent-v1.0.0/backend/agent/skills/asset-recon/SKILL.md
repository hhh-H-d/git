---
name: asset-recon
description: >
  资产侦查：仅 sctbc.net。使用 internet_asset_discovery（Hunter/FOFA/Quake HTTP），不走 MCP Quake。
---

# 范围

仅允许查询 **sctbc.net** 及其子域。禁止其他域名。

# 工具

- `internet_asset_discovery`：默认 source=quake；失败时可改 hunter / fofa
- `internet_discovery_sources`：查看可用平台与凭据配置入口
