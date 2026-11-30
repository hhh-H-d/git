#!/usr/bin/env python3
"""生成学生作品 Word 文档（设计/开发/测试/总结/合规）。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "学生作品"
OUT.mkdir(parents=True, exist_ok=True)

AUTHOR = "课程设计作者"
SCHOOL = "（填写学校名称）"
MAJOR = "网络安全 / 信息安全"
DATE = "2026年9月"
PROJECT = "SecOpsAgent"
TITLE_CN = "基于多智能体协作的网络安全运营系统设计与实现"


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("CMD FAIL:", " ".join(cmd[:6]), file=sys.stderr)
        print(r.stderr or r.stdout, file=sys.stderr)
        raise SystemExit(r.returncode)


def p(text: str, style: str = "Normal", **extra) -> dict:
    props = {
        "text": text,
        "style": style,
        "font": "宋体",
        "size": "12pt",
        "spaceAfter": "6pt",
        "lineSpacing": "1.5x",
    }
    if style == "Heading1":
        props.update(size="18pt", bold="true", font="黑体", spaceBefore="18pt", spaceAfter="10pt")
    elif style == "Heading2":
        props.update(size="14pt", bold="true", font="黑体", spaceBefore="12pt", spaceAfter="8pt")
    elif style == "Heading3":
        props.update(size="12pt", bold="true", font="黑体", spaceBefore="10pt", spaceAfter="6pt")
    elif style == "Title":
        props.update(size="22pt", bold="true", font="黑体", align="center", spaceAfter="18pt")
    props.update({k: str(v) for k, v in extra.items()})
    return {"command": "add", "parent": "/body", "type": "paragraph", "props": props}


def body(text: str, **extra) -> dict:
    return p(text, "Normal", firstLineIndent="24pt", **extra)


def h1(t: str) -> dict:
    return p(t, "Heading1")


def h2(t: str) -> dict:
    return p(t, "Heading2")


def h3(t: str) -> dict:
    return p(t, "Heading3")


def bullet(text: str) -> dict:
    return p(text, listStyle="bullet", spaceAfter="4pt", firstLineIndent="0")


def center(text: str, **extra) -> dict:
    return p(text, align="center", firstLineIndent="0", **extra)


def blank() -> dict:
    return p(" ", spaceAfter="6pt", firstLineIndent="0")


def cover_cmds(doc_title: str, doc_type: str) -> list[dict]:
    return [
        {"command": "set", "path": "/", "props": {
            "title": f"{doc_title}",
            "author": AUTHOR,
            "description": f"{PROJECT} {doc_type}",
            "keywords": "网络安全,多智能体,课程设计,SecOpsAgent",
            "docDefaults.font": "宋体",
            "docDefaults.fontSize": "12pt",
        }},
        blank(), blank(), blank(),
        center(SCHOOL, size="16pt", font="黑体"),
        center(MAJOR, size="14pt"),
        blank(), blank(),
        center(TITLE_CN, size="20pt", bold="true", font="黑体"),
        center(f"— {doc_type} —", size="16pt", font="黑体", spaceBefore="12pt"),
        blank(), blank(), blank(),
        center(f"作品名称：{PROJECT}", size="12pt"),
        center(f"文档类型：{doc_type}", size="12pt"),
        center(f"完成日期：{DATE}", size="12pt"),
        center("说明：本文件为课程设计 / 实训学生作品文档，仅用于教学与学习交流。", size="10.5pt", spaceBefore="24pt"),
        {"command": "add", "parent": "/body", "type": "break", "props": {"breakType": "page"}},
        p("目录", "Heading1", align="center"),
        {"command": "add", "parent": "/body", "type": "toc", "props": {}},
        {"command": "add", "parent": "/body", "type": "break", "props": {"breakType": "page"}},
    ]


def finalize(path: Path, cmds: list[dict]) -> None:
    if path.exists():
        path.unlink()
    run(["officecli", "create", str(path)])
    batch = path.with_suffix(".batch.json")
    batch.write_text(json.dumps(cmds, ensure_ascii=False), encoding="utf-8")
    run(["officecli", "batch", str(path), "--input", str(batch), "--json"])
    run([
        "officecli", "add", str(path), "/", "--type", "footer",
        "--prop", "type=default", "--prop", "size=9pt", "--prop", "align=center",
        "--prop", "text=SecOpsAgent 学生作品  ·  第 ", "--prop", "field=page",
    ])
    batch.unlink(missing_ok=True)
    print("OK", path)


def design_doc() -> None:
    path = OUT / "01-设计文档.docx"
    c = cover_cmds("设计文档", "设计文档")
    c += [
        h1("1 引言"),
        h2("1.1 编写目的"),
        body("本文档旨在说明《基于多智能体协作的网络安全运营系统》（以下简称本系统或 SecOpsAgent）的总体设计思路、功能划分、技术选型与关键设计，作为后续编码实现、联调测试与课程答辩的依据。文档面向指导教师、评审教师以及参与本作品开发的同学阅读。"),
        h2("1.2 项目背景"),
        body("随着高等院校与企事业单位信息系统规模不断扩大，安全运营工作呈现“告警多、资产散、工具杂、人工研判成本高”等特点。传统方式往往依赖运维人员在多个平台之间切换查询，效率较低，且结果难以形成统一报告。近年来，大语言模型（LLM）与智能体（Agent）技术快速发展，为“用自然语言驱动安全工具、自动编排侦查与扫描流程”提供了新的可能。"),
        body("本作品以教学与实训为目标，设计并实现一套轻量级网络安全运营智能体系统：通过编排型主智能体协调资产侦查子智能体与漏洞扫描子智能体，结合网络空间测绘、漏洞扫描器与可选的安全平台 MCP 工具，辅助完成授权范围内的资产发现、漏洞初筛与运营报告整理。"),
        h2("1.3 设计原则"),
        bullet("教学可用：部署简单，依赖清晰，便于课堂演示与课后复现。"),
        bullet("职责分离：侦查、扫描、编排分层，避免单智能体工具过载。"),
        bullet("声明式配置：智能体能力以 Markdown 描述，降低改提示词与改代码的耦合。"),
        bullet("安全合规：强调授权范围，禁止将系统用于未授权目标；扫描结果标注为工具命中、未经人工复核。"),
        bullet("可扩展：通过 MCP 与工具注册机制接入新的安全能力。"),
        h2("1.4 术语说明"),
        bullet("Agent（智能体）：能够调用工具并完成多步任务的 LLM 驱动单元。"),
        bullet("MCP：Model Context Protocol，用于挂载外部工具服务。"),
        bullet("Quake：网络空间测绘平台，用于互联网暴露面查询。"),
        bullet("fscan：开源漏洞扫描器，用于对本机给定目标执行 PoC 检测。"),
        bullet("XDR：扩展检测与响应类安全平台（本作品通过 MCP 对接其查询能力）。"),

        h1("2 需求分析"),
        h2("2.1 业务需求"),
        body("在授权前提下，使用者希望用自然语言提出运营问题（例如查询某主域互联网暴露资产、对指定 URL 做漏洞初扫、汇总近期平台告警），系统应能自动选择合适工具、展示中间步骤，并给出可读的中文结论或报告草稿。"),
        h2("2.2 功能需求"),
        bullet("FR-01 多智能体对话：支持选择主智能体或子智能体进行多轮对话。"),
        bullet("FR-02 资产侦查：委派侦查智能体调用 Quake（MCP 或 HTTP）查询互联网资产。"),
        bullet("FR-03 漏洞扫描：委派扫描智能体调用本机 fscan，对目标 URL/IP 扫描并回报命中。"),
        bullet("FR-04 平台查询：主智能体可通过 MCP 查询 XDR 侧告警、漏洞、资产等（视配置而定）。"),
        bullet("FR-05 系统配置：在界面中配置 LLM、MCP Server，并缓存工具列表。"),
        bullet("FR-06 任务与产物：运营任务可产生工作区文件与扫描结果产物。"),
        h2("2.3 非功能需求"),
        bullet("NFR-01 本机可运行：默认监听 127.0.0.1，适合实验环境。"),
        bullet("NFR-02 可测试：关键模块提供 pytest 单元/集成测试。"),
        bullet("NFR-03 可观测：对话过程展示思考与工具调用时间线。"),
        bullet("NFR-04 配置持久化：模型与 MCP 配置写入 SQLite，减少明文密钥散落。"),

        h1("3 总体设计"),
        h2("3.1 逻辑架构"),
        body("系统采用前后端分离架构。浏览器访问 Vite 前端，经代理访问 FastAPI 后端。后端负责智能体装载、工具执行、MCP 桥接、会话流式输出与数据持久化；本机 fscan 以子进程方式调用；Quake / XDR 等通过 HTTP 或 MCP 访问。"),
        bullet("表现层：React 对话台、设置页、工具库页。"),
        bullet("应用层：Agent Service、Chat / Ops API、流式事件。"),
        bullet("智能体层：网络安全运营经理 + 资产侦查 + 漏洞扫描。"),
        bullet("工具层：Quake、fscan、Skill 加载、系统时间、MCP 工具包装。"),
        bullet("数据层：SQLite（设置/任务）、工作区与 artifacts 文件。"),
        h2("3.2 智能体协作设计"),
        body("主智能体（网络安全运营经理）负责任务分解与结果汇总；资产侦查智能体专注 Quake 测绘；漏洞扫描智能体专注 fscan 扫描。主智能体通过委派工具（recon_agent / scan_agent）调用子智能体，形成“编排—执行—回报”闭环。漏洞扫描链路刻意不挂载 Quake，避免职责混淆。"),
        h2("3.3 技术选型"),
        bullet("后端：Python 3.11+、FastAPI、LangChain / LangGraph、SQLAlchemy、SQLite。"),
        bullet("前端：React + TypeScript + Vite。"),
        bullet("模型接入：OpenAI 兼容接口（可通过 LiteLLM 等适配）。"),
        bullet("扫描器：fscan（项目 bin/fscan）。"),
        bullet("扩展：MCP Hub 管理外部工具服务。"),

        h1("4 详细设计"),
        h2("4.1 声明式 Agent 配置"),
        body("每个智能体对应 backend/agent/agents/*.md。文件前半为 YAML frontmatter（工具列表、子智能体、技能绑定等），后半为系统提示词。工厂模块按定义创建 LangGraph Agent，并按需挂载 MCP 与 HTTP 回退工具。"),
        h2("4.2 工具设计要点"),
        h3("4.2.1 fscan 扫描工具"),
        body("fscan_scan / fscan_scan_file 封装本机二进制调用。默认采用官方文档推荐的 -t 目标写法，并以 -json 输出结果；默认严重度过滤 high,critical；保留指纹阶段以配合 requires 门控；不调用 Quake。结果解析兼容官方 info 字段结构。"),
        h3("4.2.2 Quake 查询工具"),
        body("侦查智能体以 Quake MCP 为主、HTTP 为辅。对高阶会员字段在客户端侧做查询守卫，避免无效调用。提示词要求优先使用 domain、cert、port 等通用 DSL。"),
        h3("4.2.3 XDR 资产展示"),
        body("针对资产库 IP 段补零存储（如 010.100.004.101），设计规范化规则与技能说明，对外展示标准 IP，减少运维误读。"),
        h2("4.3 接口设计（摘要）"),
        bullet("GET /api/health：健康检查。"),
        bullet("GET /api/agents：智能体列表。"),
        bullet("POST /api/agents/{id}/chat：对话（支持历史上下文与 SSE）。"),
        bullet("GET/PUT /api/settings/llm：模型配置。"),
        bullet("MCP 相关：服务器增删改查、测试同步工具。"),
        bullet("POST /api/ops/run：运营任务流式执行。"),
        h2("4.4 数据设计"),
        body("SQLite 库文件默认位于 data/secops.db，保存系统设置、MCP 配置、任务与事件等。扫描产物写入 data/workspaces 与 data/artifacts，便于复查。密钥类信息优先写入数据库配置项，不以项目根目录明文 .env 作为唯一来源。"),

        h1("5 安全与边界设计"),
        body("本系统默认绑定本机回环地址，定位为实验与课程环境。设计上明确：仅可对已获授权的资产开展测绘与扫描；扫描命中不等于已确认漏洞，报告须注明工具结论属性；禁止将本作品用于未授权渗透、攻击演练或违法用途。更完整表述见《合规声明》。"),

        h1("6 本章小结"),
        body("本章从需求出发给出了本系统的总体与详细设计。下一阶段开发将据此实现声明式智能体装载、工具封装、前后端联调与自动化测试，并在总结报告中回顾实现效果与不足。"),
    ]
    finalize(path, c)


def dev_doc() -> None:
    path = OUT / "02-开发文档.docx"
    c = cover_cmds("开发文档", "开发文档")
    c += [
        h1("1 文档说明"),
        body("本文档说明 SecOpsAgent 的开发环境、目录结构、核心模块实现要点、本地运行与扩展方式，供课程设计过程记录与后续维护参考。文中路径均相对于项目根目录。"),

        h1("2 开发环境"),
        bullet("操作系统：macOS / Linux（Windows 需使用对应 fscan 可执行文件）。"),
        bullet("Python 3.11+，建议使用项目虚拟环境 .venv。"),
        bullet("Node.js 18+ 与 npm（前端）。"),
        bullet("可选：将 fscan 二进制放置于 bin/fscan 并赋予执行权限。"),
        bullet("依赖安装：pip install -r requirements.txt；前端 npm install。"),

        h1("3 工程结构"),
        bullet("main.py：后端启动入口。"),
        bullet("backend/api：FastAPI 路由与模式定义。"),
        bullet("backend/agent：智能体装载、工厂、运行时、工具与 skills。"),
        bullet("backend/mcp_hub：MCP 服务器配置、桥接与工具包装。"),
        bullet("backend/llm：模型客户端与运行时配置。"),
        bullet("backend/db：SQLite 与应用设置。"),
        bullet("backend/tests：pytest 测试用例。"),
        bullet("frontend/src：对话页、设置页、工具库与组件。"),
        bullet("scripts/：部署与启停脚本。"),
        bullet("docs/：部署说明与本套学生作品文档。"),
        bullet("bin/：本地第三方二进制（fscan）。"),

        h1("4 核心模块开发说明"),
        h2("4.1 智能体装载与工厂"),
        body("loader.py 解析 agents/*.md 的 frontmatter 与正文；factory.py 调用 create_agent 组装模型、工具与中间件，并缓存图实例。子智能体通过 graph/subagents.py 暴露为委派工具。技能内容由 skills 绑定拼入系统提示，也可由 list_skills / load_skill 按需加载。"),
        h2("4.2 对话与流式输出"),
        body("聊天接口支持 history 多轮上下文，工作区映射到 data/workspaces。运行时通过 SSE 推送思考、工具调用与最终回复，前端 AgentStepTimeline 等组件进行可视化展示，便于演示“智能体如何一步步调用工具”。"),
        h2("4.3 Quake 与 MCP"),
        body("MCP Hub 支持 stdio / SSE / streamable HTTP，用于挂载 XDR 等外部工具。互联网测绘（Quake / Hunter / FOFA）不再走 MCP，而由 internet_asset_discovery 经系统设置凭据直接调用 HTTP API。"),
        h2("4.4 fscan 工具实现"),
        body("fscan_tools.py 负责拼接命令行并解析 JSON。开发时需注意 fscan 3.x 参数语义：-json 后必须跟文件路径；严重度使用 -S；-s 表示 PoC 关键词搜索。默认命令风格对齐官方文档的 -t 用法，并加入并发、限速、短超时等提速参数。路径解析统一相对项目根（bin/fscan）。"),
        h2("4.5 前端开发要点"),
        body("设置页可管理 MCP 工具列表展示（卡片式短名 + 可展开说明）；对话页维护会话历史并流式渲染。样式集中于 app.css，注意中文与等宽工具名的可读性。"),

        h1("5 配置与运行"),
        h2("5.1 推荐启动方式"),
        body("执行 ./scripts/deploy.sh all 或分别启动后端 python main.py 与前端 npm run dev。访问 http://127.0.0.1:5173/ui/ ，于「系统设置」中填写模型 Base URL、API Key、默认模型，并添加/测试 MCP。"),
        h2("5.2 关键配置项"),
        bullet("LLM：写入 SQLite app / llm 配置。"),
        bullet("fscan_path：默认 bin/fscan（应用配置 / SQLite）。"),
        bullet("fscan_timeout：扫描总超时（应用配置 / SQLite）。"),
        bullet("DATABASE_URL：默认 SQLite data/secops.db。"),
        h2("5.3 新增工具或智能体的步骤"),
        bullet("使用 @register_tool 注册工具并在 tools/__init__.py 导入。"),
        bullet("新建 agents/某Agent.md，配置 tools / skills / delegate_tool_name。"),
        bullet("若为子智能体，将其 ID 写入运营经理的 subagents 列表。"),
        bullet("补充对应 pytest 用例后提交。"),

        h1("6 编码规范与注意事项"),
        bullet("提示词与用户可见文案使用中文；代码标识符保持英文。"),
        bullet("工具失败应返回结构化 JSON 错误，便于模型解释，避免裸堆栈直接展示给用户。"),
        bullet("改动 Agent 定义或工具后需重启后端以刷新图缓存。"),
        bullet("勿将真实生产密钥提交到版本库。"),

        h1("7 本章小结"),
        body("本开发文档归纳了环境搭建、模块职责与扩展步骤。具体测试方法与结果见《测试文档》，作品回顾见《总结报告》。"),
    ]
    finalize(path, c)


def test_doc() -> None:
    path = OUT / "03-测试文档.docx"
    c = cover_cmds("测试文档", "测试文档")
    c += [
        h1("1 测试概述"),
        body("为验证 SecOpsAgent 关键功能的正确性与稳定性，本作品在开发过程中编写并执行了基于 pytest 的自动化测试，并结合手工功能测试覆盖对话、配置与扫描等场景。本文档说明测试环境、测试范围、用例设计、执行结果及缺陷说明。"),
        h2("1.1 测试目标"),
        bullet("验证智能体定义装载与工具注册完整。"),
        bullet("验证 fscan 命令行拼装符合官方参数约定。"),
        bullet("验证 Quake 查询守卫、错误提示与配置读取。"),
        bullet("验证 MCP 默认挂载策略（扫描智能体不挂 Quake）。"),
        bullet("验证聊天上下文裁剪、IP 规范化、设置读写等基础能力。"),
        h2("1.2 测试环境"),
        bullet("Python 虚拟环境 + pytest。"),
        bullet("项目路径：本地开发目录；fscan 使用 bin/fscan（如存在）。"),
        bullet("命令：在项目根执行 PYTHONPATH=backend pytest backend/tests -q"),

        h1("2 测试范围"),
        h2("2.1 自动化测试范围"),
        bullet("test_basic：Agent/Skill/工具注册冒烟。"),
        bullet("test_fscan_path / test_fscan_tools：路径解析与命令行、JSON 解析。"),
        bullet("test_quake_*：客户端、错误码、查询守卫、MCP 相关。"),
        bullet("test_mcp_defaults：内置 MCP 挂载名单与剥离扫描 Agent。"),
        bullet("test_chat_context：多轮历史组装。"),
        bullet("test_ip_utils：补零 IP 规范化。"),
        bullet("test_settings / test_db：配置与数据库基础。"),
        h2("2.2 手工测试范围"),
        bullet("前端启动与页面可达。"),
        bullet("系统设置中配置 LLM 并测试连通。"),
        bullet("对话页选择运营经理 / 子智能体提问。"),
        bullet("在授权目标上尝试 fscan 扫描（可选）。"),
        bullet("MCP 工具列表展示与同步。"),

        h1("3 主要测试用例"),
        h2("3.1 智能体装载"),
        body("前置：无。步骤：调用 load_all_agents。预期：存在网络安全运营经理、资产侦查Agent、漏洞扫描Agent；运营经理 subagents 包含后两者；漏洞扫描工具列表不含 hypothesis/evidence 账本工具，保留 fscan 与 list_skills/load_skill。"),
        h2("3.2 fscan 命令拼装"),
        body("前置：Mock subprocess。步骤：调用 _run_fscan 传入双目标。预期：命令包含 -t 且为逗号分隔；包含 -json <path>、-S、-aggressive、-smart；不含 -nf；过长目标回退 -T。"),
        h2("3.3 Quake 高级字段守卫"),
        body("前置：构造含 owner: 等字段的查询。步骤：validate_quake_query。预期：抛出或返回明确错误，提示改用允许字段。"),
        h2("3.4 MCP 挂载策略"),
        body("前置：临时 SQLite。步骤：ensure_builtin_servers 后检查 attach_agent_ids；再人为写回含漏洞扫描Agent 后再次 ensure。预期：默认仅资产侦查Agent；扫描 Agent 被剥离。"),
        h2("3.5 IP 规范化"),
        body("步骤：normalize_dotted_ip('010.100.004.101')。预期：'10.100.4.101'。"),

        h1("4 测试执行记录"),
        body("在本作品整理文档时于本地执行全量 backend/tests，结果为：32 passed（约数秒级完成）。表明当前仓库内自动化用例均通过。若运行环境缺少个别可选依赖或 fscan 二进制，不影响上述已 Mock 的单元测试结论；真实扫描需另行在本机安装 fscan 后做手工验证。"),
        h2("4.1 结果汇总"),
        bullet("自动化用例：全部通过（32）。"),
        bullet("阻断级缺陷：测试执行期间未发现。"),
        bullet("遗留改进：可补充前端 E2E、真实 Quake/fscan 联调的集成测试（需密钥与授权靶标）。"),

        h1("5 缺陷与风险说明"),
        bullet("真实外网测绘与扫描依赖密钥、积分与网络，不宜在无授权情况下做压力测试。"),
        bullet("大模型输出具有不确定性，同一提示可能产生不同工具调用路径，需以工具返回为准。"),
        bullet("fscan 无命中时可能不生成 json 文件，实现上已按空结果处理，手工测试时应予以理解。"),

        h1("6 测试结论"),
        body("在现有自动化测试覆盖范围内，系统关键模块行为符合设计预期，可作为课程演示与功能验收的基础依据。建议在答辩演示前，于授权环境完成一次端到端手工走查（配置模型 → 侦查或扫描 → 查看回复与时间线）。"),
    ]
    finalize(path, c)


def summary_doc() -> None:
    path = OUT / "04-总结报告.docx"
    c = cover_cmds("总结报告", "总结报告")
    c += [
        h1("1 作品简介"),
        body(f"本作品名称拟定为「{TITLE_CN}」，工程名 {PROJECT}。作品围绕网络安全运营场景，探索将大模型智能体与测绘、扫描、平台查询等工具相结合的可行路径，完成了从需求分析、系统设计、编码实现到测试验证的较完整课程设计闭环。"),

        h1("2 完成的主要工作"),
        bullet("搭建 FastAPI + React 的本机可运行架构，支持对话式安全运营交互。"),
        bullet("实现声明式 Markdown 智能体配置，降低提示词与代码耦合。"),
        bullet("完成运营经理、资产侦查、漏洞扫描三类智能体分工与委派。"),
        bullet("接入 Quake（MCP/HTTP）与本机 fscan 扫描，并按官方文档优化扫描参数。"),
        bullet("实现 MCP 管理界面、工具列表可读性优化、聊天流式时间线等体验改进。"),
        bullet("将模型与 MCP 配置持久化到 SQLite，完善基础自动化测试（当前 32 项通过）。"),
        bullet("编写设计、开发、测试、总结与合规等配套文档，便于教学检查与答辩。"),

        h1("3 技术收获"),
        body("通过本作品，较系统地练习了前后端分离开发、智能体工具调用编排、外部安全工具封装、以及面向中文使用者的提示词与产品文案组织。尤其加深了对「工具参数必须与上游软件版本语义一致」的认识（例如 fscan 3.x 的 -json / -S / -t），也体会到多智能体分工对控制上下文长度与职责边界的价值。"),

        h1("4 存在的不足"),
        bullet("真实靶场与长期运营数据不足，端到端效果更多依赖演示环境。"),
        bullet("前端自动化测试与性能压测覆盖有限。"),
        bullet("报告生成仍依赖模型归纳能力，格式化模板可进一步工程化。"),
        bullet("权限、多租户、审计等生产级能力未作为本课程范围展开。"),

        h1("5 改进展望"),
        bullet("增加授权靶标管理与扫描任务队列，避免同步长耗时阻塞。"),
        bullet("补充 Playwright 等前端 E2E 与演示脚本。"),
        bullet("丰富运营报告导出（Markdown/Word）与命中结果对照复核流程。"),
        bullet("在合规前提下探索更多只读类安全平台 MCP 能力。"),

        h1("6 心得体会"),
        body("安全类作品既要追求功能完整，更要时刻牢记法律与伦理边界。本作品在设计上反复强调授权范围、结果需人工复核、以及禁止未授权使用，正是为了把“技术能力”放在“正确使用”的前提之下。作为学生作品，系统尚有许多可打磨之处，但已经能够支撑课堂演示与课程设计答辩，为后续深入学习智能安全运营打下基础。"),

        h1("7 致谢"),
        body("感谢指导教师在选题、进度与规范方面的指导，感谢开源社区提供的 fscan、LangChain、FastAPI 等优秀项目。文中如有疏漏，恳请批评指正。"),
    ]
    finalize(path, c)


def compliance_doc() -> None:
    path = OUT / "05-合规声明.docx"
    c = cover_cmds("合规声明", "合规声明")
    c += [
        h1("1 声明目的"),
        body("为明确 SecOpsAgent（本学生作品）的使用边界、法律责任与数据安全要求，特制定本合规声明。凡下载、部署、演示或二次修改本作品的人员，均应仔细阅读并遵守本声明。如不同意，应立即停止使用并删除相关副本。"),

        h1("2 作品性质"),
        body("本作品为课程设计 / 实训教学用途的学习型软件，用于演示多智能体与安全工具的集成方法，不构成对任何单位的正式安全服务承诺，也不保证漏洞发现的完备性、准确性或时效性。扫描或查询结果仅供学习讨论，不能替代持证人员出具的正式评估报告。"),

        h1("3 合法授权原则"),
        bullet("仅允许在使用者拥有合法授权的系统、网站、IP 段或实验靶场上使用本作品的测绘与扫描能力。"),
        bullet("禁止对本作品未获书面或等效授权的第三方资产实施扫描、爆破、利用或持续性探测。"),
        bullet("禁止将本作品用于任何破坏计算机信息系统、窃取数据、勒索、诈骗或其他违法犯罪活动。"),
        bullet("在校园网或单位内网演示前，应事先取得网络与信息管理部门或指导教师同意。"),

        h1("4 工具与数据使用说明"),
        bullet("fscan、Quake、XDR 等均为第三方工具或平台，使用者须同时遵守其自身许可协议、服务条款与当地法律法规。"),
        bullet("API 密钥、Token 等凭据应由使用者自行保管，不得提交到公开仓库或分享给无关人员。"),
        bullet("本作品可能在本地 SQLite 与工作区目录保存对话、配置与扫描产物，部署者有责任做好访问控制与定期清理。"),
        bullet("涉及个人信息或敏感数据的内容，应遵循最小化收集原则，并在实验结束后及时删除。"),

        h1("5 结果解读与传播"),
        body("自动化扫描命中不等同于可利用漏洞，更不等同于业务风险已确认。对外汇报或课程展示时，应注明“工具初筛结果、未经完整人工验证”，避免造成误解或恐慌。未经授权，不得公开可能危害真实系统安全的细节（如未修复漏洞的精确利用步骤）。"),

        h1("6 免责条款"),
        body("因使用者违反法律法规、未获授权使用、错误配置、模型幻觉、第三方服务变更或不可抗力等导致的任何直接或间接损失，本作品作者与指导教师在法律允许范围内不承担责任。使用者应自行承担因其行为产生的全部后果。"),

        h1("7 开源组件致谢与许可"),
        body("本作品开发过程中使用了若干开源组件与工具。二次分发时，应保留相关开源许可证要求的版权与声明信息，不得剥离或篡改依法应保留的许可文本。"),

        h1("8 签署确认"),
        body("本人已阅读并理解本合规声明全部内容，承诺仅在合法授权与教学研究范围内使用本作品，对违反本声明造成的后果自愿承担相应责任。"),
        blank(), blank(),
        p("使用者签名：________________    日期：____年__月__日", firstLineIndent="0", spaceBefore="12pt"),
        blank(),
        p("指导教师意见：________________________________", firstLineIndent="0"),
        blank(), blank(),
        center("— 声明结束 —", size="11pt", spaceBefore="24pt"),
    ]
    finalize(path, c)


def main() -> None:
    design_doc()
    dev_doc()
    test_doc()
    summary_doc()
    compliance_doc()
    # index readme
    readme = OUT / "README.md"
    readme.write_text(
        "# 学生作品文档\n\n"
        f"作品：{TITLE_CN}（{PROJECT}）\n\n"
        "| 文件 | 说明 |\n|------|------|\n"
        "| 01-设计文档.docx | 需求与系统设计 |\n"
        "| 02-开发文档.docx | 环境、结构与实现要点 |\n"
        "| 03-测试文档.docx | 用例与测试记录 |\n"
        "| 04-总结报告.docx | 工作总结与展望 |\n"
        "| 05-合规声明.docx | 授权与免责声明 |\n\n"
        "请将封面中的学校、专业、作者等信息按实际情况替换。\n",
        encoding="utf-8",
    )
    print("ALL DONE ->", OUT)


if __name__ == "__main__":
    main()
