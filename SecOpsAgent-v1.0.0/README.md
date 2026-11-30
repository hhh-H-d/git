# SecOpsAgent

面向授权场景的**网络安全运营 Agent**：Markdown 声明式智能体 + FastAPI + SQLite + 浅色对话前端。编排资产侦查与漏洞扫描，产出运营报告。

- 后端 API：`http://127.0.0.1:8000`
- 前端：`http://127.0.0.1:5173/ui/`（Vite 代理 `/api` → 8000）

完整部署、依赖与排障见 **[docs/deploy.md](docs/deploy.md)**。  
学生作品文档：[docs/学生作品/](docs/学生作品/) · 产品介绍：[docs/产品介绍/](docs/产品介绍/)

## 依赖环境（摘要）

| 必需 | 可选 / 按需 |
|------|-------------|
| Python **3.11+**、Node.js **18+** / npm | LLM API（系统设置） |
| `pip install -r requirements.txt` | 测绘凭据 Quake/Hunter/FOFA（系统设置） |
| `frontend` 下 `npm install` | MCP / XDR（告警研判，系统设置） |
| **`bin/fscan`**（文件名必须固定，见下） | |

### fscan 文件命名（重要）

扫描组件默认只认项目根下的固定路径，**不要**使用带版本号的文件名：

| 正确 | 错误（用不了 / 默认找不到） |
|------|------------------------------|
| `bin/fscan`（Windows：`bin/fscan.exe`） | `bin/fscan_1.8.4`、`bin/fscan-amd64`、`bin/fscan_linux` 等 |

从官方 Releases 下载后若带版本号，请重命名为 `fscan` / `fscan.exe`，并执行 `chmod +x bin/fscan`。详见 [bin/README.md](bin/README.md)。正式发布包已内置 `bin/fscan`。

## 数据落盘

```
data/
├── secops.db              # SQLite（任务 / 事件 / 产物 / LLM·凭据·MCP）
├── artifacts/YYYYMMDD/{job_id}/
│   ├── report.md
│   ├── findings.json
│   └── summary.json
└── workspaces/{job_id}/   # 默认扫描工作区（fscan 等）
```

## 快速开始

```bash
cd /path/to/scgszy
chmod +x scripts/*.sh
./scripts/deploy.sh all
```

启动后打开前端 → **系统设置**：配置 LLM、测绘凭据，按需配置 MCP。发布包已含 `bin/fscan`；若自行补齐请保证文件名为 `bin/fscan`（见上文命名说明）。

或手动：

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 终端 1：API
python main.py

# 终端 2：前端
cd frontend && npm install && npm run dev
```

## 脚本

| 命令 | 说明 |
|------|------|
| `./scripts/deploy.sh check` | 检查 Python / Node / fscan / 数据库 |
| `./scripts/deploy.sh all` | 安装依赖并启动前后端 |
| `./scripts/service.sh start all` | 启动后端 :8000 + 前端 :5173 |
| `./scripts/service.sh status` | 查看状态 |
| `./scripts/service.sh stop all` | 停止 |

## API（常用）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/agents` | Agent 列表 |
| POST | `/api/agents/{id}/chat` | 对话 |
| GET/PUT | `/api/settings/llm` | OpenAI 兼容模型配置 |
| POST | `/api/settings/llm/test` | 测试模型连通 |
| GET/PUT | `/api/settings/credentials` | 测绘凭据（掩码回读） |
| POST | `/api/ops/run` | 运营任务 SSE |
| GET | `/api/ops/jobs` | 任务历史 |

## 环境变量

密钥、模型与测绘凭据**不走环境变量**，请在「系统设置」写入 SQLite。进程级可选变量：

| 变量 | 说明 |
|------|------|
| `DATABASE_URL` | 可选，覆盖默认 SQLite `data/secops.db` |
| `SECOPS_HOST` / `SECOPS_PORT` | 后端，默认 `127.0.0.1:8000` |
| `SECOPS_FRONTEND_HOST` / `SECOPS_FRONTEND_PORT` | 前端，默认 `127.0.0.1:5173` |
| `SECOPS_RELOAD` | 后端热重载，默认 `1`；稳定跑可设 `0` |
| `CORS_ORIGINS` | API 跨域（可选） |

详见 [docs/deploy.md](docs/deploy.md) 与 [.env.example](.env.example)。

## 发布包

当前版本见根目录 `VERSION` / [CHANGELOG.md](CHANGELOG.md)。生成本地源码发布包：

```bash
./scripts/package_release.sh
# → release/SecOpsAgent-vX.Y.Z.zip
# → release/SecOpsAgent-vX.Y.Z.sha256
```

包内**含** `bin/fscan`；**不含** `.venv`、`node_modules`、数据库，以及 `docs/学生作品/`、`docs/产品介绍/`。安装步骤见 `docs/deploy.md`。
