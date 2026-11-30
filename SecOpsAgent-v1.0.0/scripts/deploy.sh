#!/usr/bin/env bash
set -euo pipefail

# SecOpsAgent 部署 / 安装
#
# 架构保持不变：后端 API :8000，前端 Vite :5173（Vite 代理 /api → 8000）。
# 不包含 Nginx，也不由后端托管前端静态资源。
#
# 用法:
#   ./scripts/deploy.sh check|install|start|stop|restart|status|logs|all

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_common.sh
source "${SCRIPT_DIR}/_common.sh"

PROJECT_DIR="${SECOPS_PROJECT_DIR}"
ENV_FILE="${SECOPS_ENV_FILE}"
FRONTEND_DIR="${PROJECT_DIR}/frontend"

ACTION=""

usage() {
    cat <<EOF
SecOpsAgent 部署脚本（后端 :8000 + 前端 :5173）

用法:
  ./scripts/deploy.sh <命令>

命令:
  check     检查 Python / Node / SQLite 配置 / fscan
  install   创建 venv、安装 pip 与 npm 依赖
  start     启动后端 + 前端（同 service.sh）
  stop      停止
  restart   重启
  status    状态
  logs      跟踪日志
  all       install → start

说明:
  日常启停也可直接用 ./scripts/service.sh
  访问前端: http://127.0.0.1:5173/ui/
  健康检查: http://127.0.0.1:8000/api/health
  部署文档: docs/deploy.md
EOF
}

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            check|install|start|stop|restart|status|logs|all)
                ACTION="$1"
                shift
                ;;
            -h|--help)
                usage
                exit 0
                ;;
            *)
                secops_error "未知参数: $1"
                usage
                exit 1
                ;;
        esac
    done
    [[ -n "${ACTION}" ]] || { usage; exit 1; }
}

cmd_check() {
    secops_ensure_runtime_dirs
    secops_check_command python3 "需要 Python 3.11+"
    python3 - <<'PY'
import sys
v = sys.version_info
print(f"Python {v.major}.{v.minor}.{v.micro}")
raise SystemExit(0 if v >= (3, 11) else 1)
PY
    if [[ -x "${SECOPS_VENV}/bin/python" ]]; then
        secops_log "✓ venv: ${SECOPS_VENV}"
    else
        secops_log "! venv 不存在（install 时创建）"
    fi
    if [[ -f "${PROJECT_DIR}/data/secops.db" ]]; then
        secops_log "✓ SQLite 配置库 data/secops.db 存在"
    else
        secops_log "! 尚未生成 data/secops.db（首次启动后端后创建）"
    fi
    if [[ -f "${ENV_FILE}" ]]; then
        secops_log "! 存在旧 .env（启动后端后将迁入 SQLite 并删除）"
    fi
    if command -v node >/dev/null 2>&1; then
        secops_log "✓ Node $(node -v)"
    else
        secops_log "! 未安装 Node（前端需要）"
    fi
    if command -v npm >/dev/null 2>&1; then
        secops_log "✓ npm $(npm -v)"
    else
        secops_log "! 未安装 npm"
    fi
    if [[ -x "${PROJECT_DIR}/bin/fscan" || -x "${PROJECT_DIR}/bin/fscan.exe" ]]; then
        secops_log "✓ fscan 可执行文件已就绪"
    else
        secops_log "! 未找到 bin/fscan（扫描需自行放入，见 bin/README.md）"
    fi
}

cmd_install() {
    secops_ensure_runtime_dirs
    secops_ensure_env_file
    secops_check_command python3

    if [[ ! -d "${SECOPS_VENV}" ]]; then
        secops_log "创建虚拟环境 ${SECOPS_VENV} ..."
        python3 -m venv "${SECOPS_VENV}"
    fi
    # shellcheck disable=SC1091
    source "${SECOPS_VENV}/bin/activate"
    secops_log "安装 Python 依赖..."
    pip install -U pip
    pip install -r "${PROJECT_DIR}/requirements.txt"

    secops_check_command npm "前端需要 npm"
    secops_log "安装前端依赖..."
    (cd "${FRONTEND_DIR}" && npm install)
    secops_log "install 完成"
}

main() {
    parse_args "$@"
    case "${ACTION}" in
        check)   cmd_check ;;
        install) cmd_install ;;
        start)   exec "${SCRIPT_DIR}/service.sh" start all ;;
        stop)    exec "${SCRIPT_DIR}/service.sh" stop all ;;
        restart) exec "${SCRIPT_DIR}/service.sh" restart all ;;
        status)  exec "${SCRIPT_DIR}/service.sh" status ;;
        logs)    exec "${SCRIPT_DIR}/service.sh" logs all ;;
        all)
            cmd_install
            exec "${SCRIPT_DIR}/service.sh" start all
            ;;
    esac
}

main "$@"
