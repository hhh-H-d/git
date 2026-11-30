# SecOpsAgent 部署说明

开发与本机部署均为：**后端 API `:8000` + 前端 Vite `:5173`**。  
前端通过 Vite 代理将 `/api` 转发到 `127.0.0.1:8000`。不使用 Nginx，也不由后端托管前端静态资源。

相关文档：[README](../README.md) · [bin/fscan](../bin/README.md) · [学生作品](./学生作品/) · [产品介绍](./产品介绍/)

---

## 1. 架构

```
浏览器 ──► Vite :5173（页面，base=/ui/）
              │
              └── /api/* 代理 ──► FastAPI :8000
                                    ├── SQLite   data/secops.db
                                    │            （LLM / 测绘凭据 / MCP / 应用配置）
                                    └── 文件     data/artifacts/ 、data/workspaces/
```

| 组件 | 默认地址 |
|------|----------|
| 前端 | http://127.0.0.1:5173/ui/ |
| 后端健康检查 | http://127.0.0.1:8000/api/health |
| OpenAPI 文档 | http://127.0.0.1:8000/docs |

---

## 2. 依赖环境

### 2.1 必需

| 组件 | 版本要求 | 用途 |
|------|----------|------|
| 操作系统 | macOS / Linux（Windows 需自行适配路径与 `bin/fscan.exe`） | 运行环境 |
| Python | **3.11+**（推荐 3.11～3.13） | 后端、Agent、pytest |
| Node.js | **18+**（推荐 LTS 20/22） | 前端构建与开发服务器 |
| npm | 随 Node 附带 | 安装前端依赖 |

Python 包见项目根目录 `requirements.txt`（含 FastAPI、LangChain / LangGraph、LiteLLM、SQLAlchemy、MCP、httpx、pytest 等）。  
前端依赖见 `frontend/package.json`（React 19 + Vite 8 + TypeScript）。

### 2.2 可选（按功能）

| 组件 | 说明 |
|------|------|
| **fscan** | 漏洞扫描必需。默认文件名必须为 `bin/fscan`（Windows：`bin/fscan.exe`），**不要**用 `fscan_1.8.x` 等带版本号命名。详见 [bin/README.md](../bin/README.md)。正式发布包已内置。 |
| **LLM API** | OpenAI 兼容接口；在「系统设置 → 模型」配置 Base URL / API Key / 模型名 |
| **测绘凭据** | Quake / Hunter / FOFA 任选其一或组合；在「系统设置 → 测绘凭据」配置（写入 SQLite，不明文回传） |
| **MCP（如 XDR）** | 告警研判等；在「系统设置 → MCP」添加并挂载到「网络安全运营经理」 |

> 互联网测绘默认仅授权域名 **sctbc.net**。无测绘凭据时侦查会失败；无 fscan 时扫描会失败；无 LLM 时对话不可用。

### 2.3 不需要

- 系统级 Wireshark / tshark（流量排查能力已移除）
- 根目录 `.env` 存放密钥（已改为 SQLite；旧 `.env` 会在首次启动时迁入并删除）
- Nginx / Docker（当前脚本面向本机开发部署）

---

## 3. 一键安装并启动

```bash
cd /path/to/scgszy
chmod +x scripts/*.sh
./scripts/deploy.sh all
```

等价于：`install`（创建 `.venv`、`pip install`、`npm install`）→ `start`（后端 + 前端）。

### 3.1 首次配置（启动后必做）

打开 http://127.0.0.1:5173/ui/ → **系统设置**：

1. **模型（LLM）**：填写 Base URL、API Key、默认模型 → 保存 → 可点「测试连通」
2. **测绘凭据**：按需填写 Quake / Hunter / FOFA（FOFA 需邮箱 + Key；留空表示不改已有值）
3. **MCP**：如需 XDR 告警研判，添加 Server、测试同步工具，并确认挂载到运营经理

可选：确认 `bin/fscan` 存在且可执行（`chmod +x bin/fscan`）。若自行替换二进制，文件名必须仍为 `bin/fscan`，不可带版本号后缀。

### 3.2 手动安装（不跑一键脚本时）

```bash
cd /path/to/scgszy

# 后端
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -U pip
pip install -r requirements.txt

# 前端
cd frontend && npm install && cd ..

# 终端 1：后端
source .venv/bin/activate
python main.py                     # 默认 127.0.0.1:8000，热重载开启

# 终端 2：前端
cd frontend && npm run dev         # 默认 127.0.0.1:5173，页面 /ui/
```

### 3.3 运行检查

```bash
./scripts/deploy.sh check
# 检查：Python 版本、venv、Node/npm、data/secops.db、bin/fscan、旧 .env

curl -s http://127.0.0.1:8000/api/health
curl -sI http://127.0.0.1:5173/ui/
```

自动化测试（可选）：

```bash
source .venv/bin/activate
python -m pytest backend/tests -q
```

---

## 4. 常用命令

```bash
./scripts/deploy.sh check      # 环境检查
./scripts/deploy.sh install    # venv + pip + npm
./scripts/deploy.sh start      # 启动后端 + 前端
./scripts/deploy.sh stop
./scripts/deploy.sh restart
./scripts/deploy.sh status
./scripts/deploy.sh logs

# 可单独启停某一端
./scripts/service.sh start all
./scripts/service.sh start backend
./scripts/service.sh start frontend
./scripts/service.sh status
./scripts/service.sh logs backend
```

薄封装：`./scripts/start.sh` / `stop.sh` / `restart.sh` → `service.sh`。

日志：`logs/backend.log`、`logs/frontend.log`；PID：`.pids/`。

---

## 5. 配置说明

### 5.1 写入 SQLite 的配置（推荐界面操作）

| 类别 | 位置 | 说明 |
|------|------|------|
| LLM | 系统设置 / `GET·PUT /api/settings/llm` | Base URL、Key、模型、温度等 |
| 测绘凭据 | 系统设置 / `GET·PUT /api/settings/credentials` | Quake / Hunter / FOFA；公开接口仅返回配置状态与掩码 |
| MCP | 系统设置 / MCP 相关 API | Server 连接与工具同步；工具挂到运营经理 |
| 应用项 | `data/secops.db` 内 app 配置 | 如 `fscan_path`（默认 `bin/fscan`）、`fscan_timeout` |

**密钥与模型不从环境变量读取。** 勿把 API Key 提交到 Git。

### 5.2 进程级环境变量（非密钥）

启动脚本 / `main.py` / Vite 可读取：

| 变量 | 默认 | 说明 |
|------|------|------|
| `DATABASE_URL` | （空 → `data/secops.db`） | 覆盖 SQLite 路径 |
| `SECOPS_HOST` | `127.0.0.1` | 后端监听地址 |
| `SECOPS_PORT` | `8000` | 后端端口 |
| `SECOPS_FRONTEND_HOST` | `127.0.0.1` | 前端 host |
| `SECOPS_FRONTEND_PORT` | `5173` | 前端端口 |
| `SECOPS_RELOAD` | `1` | 后端热重载；稳定跑可设 `0` |
| `CORS_ORIGINS` | （框架默认） | API 跨域，逗号分隔源 |
| `SECOPS_VENV` | 项目 `.venv` | 指定虚拟环境路径 |
| `SECOPS_KEEP_PROXY` | `0` | 设为 `1` 时保留本机失效代理环境变量 |

说明文件：根目录 [.env.example](../.env.example)。一般**不必**创建 `.env`；若存在旧版密钥 `.env`，后端首次启动会迁入 SQLite 后删除。

更改后端端口时，请同步修改 `frontend/vite.config.ts` 中 `server.proxy["/api"].target`。

---

## 6. 数据目录

```
data/
├── secops.db                 # 设置 / 凭据 / MCP / 任务与事件
├── artifacts/YYYYMMDD/{job_id}/
│   ├── report.md
│   ├── findings.json
│   └── summary.json
└── workspaces/{job_id}/      # 扫描等工作区（含 fscan 输出）

bin/fscan                     # 可选扫描二进制
logs/                         # 启停脚本日志
.pids/                        # 进程 PID
.venv/                        # Python 虚拟环境
frontend/node_modules/        # 前端依赖
```

---

## 7. 端口冲突

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
lsof -nP -iTCP:5173 -sTCP:LISTEN
./scripts/service.sh stop all
```

或改端口：

```bash
export SECOPS_PORT=8001
export SECOPS_FRONTEND_PORT=5174
# 并修改 frontend/vite.config.ts 的 proxy target / server.port
./scripts/service.sh restart all
```

---

## 8. 故障排查

| 现象 | 处理 |
|------|------|
| 前端能开、接口失败 | `./scripts/service.sh status`；看 `logs/backend.log`；确认代理指向 8000 |
| 模型调用失败 | 系统设置中的 Base URL / API Key / 模型名；点「测试连通」 |
| 测绘失败 / 无凭据 | 系统设置 → 测绘凭据；确认对应平台 Key 有效且有额度 |
| fscan 找不到 | 确认路径为精确的 `bin/fscan`（不要用 `fscan_1.8.x`）；`chmod +x`；检查 `fscan_path` |
| 健康检查失败 | `curl http://127.0.0.1:8000/api/health`；查端口占用与 venv |
| MCP / XDR 无工具 | 设置页测试 Server；确认已挂载到「网络安全运营经理」 |
| 旧 `.env` 疑惑 | 可删；以系统设置 + `data/secops.db` 为准 |
| pip / npm 失败 | 检查网络与 Python/Node 版本；必要时换镜像源后重跑 `deploy.sh install` |

---

## 9. 安全与授权提醒

- 仅在授权范围内测绘与扫描；默认互联网测绘域名为 **sctbc.net**。
- 扫描命中为工具初筛结果，须人工复核后再用于正式结论。
- 演示截图与仓库中请对 API Key、Token 打码，勿提交真实密钥。

---

## 10. 发布包

版本号见根目录 `VERSION`，变更说明见 `CHANGELOG.md`。

```bash
./scripts/package_release.sh
# 产出：
#   release/SecOpsAgent-vX.Y.Z.zip
#   release/SecOpsAgent-vX.Y.Z.sha256
```

源码包不含运行时依赖与 `bin/fscan` 二进制；解压后按本文第 3 节安装。
