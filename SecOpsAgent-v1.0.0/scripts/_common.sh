#!/usr/bin/env bash
# SecOpsAgent 脚本公共函数（仅 source，勿直接执行）

if [[ -n "${SECOPS_COMMON_LOADED:-}" ]]; then
    return 0 2>/dev/null || exit 0
fi
SECOPS_COMMON_LOADED=1

SECOPS_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SECOPS_PROJECT_DIR="$(cd "${SECOPS_SCRIPT_DIR}/.." && pwd)"
SECOPS_DATA_DIR="${SECOPS_PROJECT_DIR}/data"
SECOPS_LOG_DIR="${SECOPS_PROJECT_DIR}/logs"
SECOPS_PID_DIR="${SECOPS_PROJECT_DIR}/.pids"
SECOPS_ENV_FILE="${SECOPS_PROJECT_DIR}/.env"
SECOPS_ENV_EXAMPLE="${SECOPS_PROJECT_DIR}/.env.example"
SECOPS_VENV="${SECOPS_VENV:-${SECOPS_PROJECT_DIR}/.venv}"

secops_log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"
}

secops_error() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $*" >&2
}

secops_check_command() {
    local cmd="$1"
    local msg="${2:-请安装 $cmd}"
    if ! command -v "$cmd" >/dev/null 2>&1; then
        secops_error "$msg"
        return 1
    fi
}

secops_ensure_runtime_dirs() {
    mkdir -p \
        "${SECOPS_LOG_DIR}" \
        "${SECOPS_PID_DIR}" \
        "${SECOPS_DATA_DIR}" \
        "${SECOPS_DATA_DIR}/artifacts" \
        "${SECOPS_DATA_DIR}/workspaces"
}

secops_ensure_env_file() {
    # 模型 / MCP 等配置在 SQLite（data/secops.db）；旧 .env 由后端首次启动迁入并删除
    if [[ -f "${SECOPS_ENV_FILE}" ]]; then
        secops_log "检测到 .env，后端启动时将迁入 SQLite 并删除"
    fi
    return 0
}

secops_activate_venv() {
    if [[ ! -x "${SECOPS_VENV}/bin/python" ]]; then
        secops_error "虚拟环境不可用: ${SECOPS_VENV}（请先 ./scripts/deploy.sh install）"
        return 1
    fi
}

secops_read_pid() {
    local file="$1"
    if [[ -f "${file}" ]]; then
        tr -d '[:space:]' <"${file}"
    fi
}

secops_is_alive() {
    local pid="${1:-}"
    [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null
}

secops_is_port_listening() {
    local port="$1"
    local host="${2:-127.0.0.1}"
    if command -v python3 >/dev/null 2>&1; then
        python3 -c "import socket;s=socket.socket();s.settimeout(0.4);s.connect(('${host}',int('${port}')));s.close()" >/dev/null 2>&1 && return 0
    fi
    if command -v nc >/dev/null 2>&1; then
        nc -z -w 1 "${host}" "${port}" >/dev/null 2>&1 && return 0
    fi
    return 1
}

secops_strip_dead_local_proxy() {
    if [[ "${SECOPS_KEEP_PROXY:-0}" == "1" ]]; then
        return 0
    fi
    local var val proxy_port
    for var in HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy; do
        val="${!var:-}"
        if [[ "${val}" =~ ^https?://(127\.0\.0\.1|localhost|\[::1\]):([0-9]+) ]]; then
            proxy_port="${BASH_REMATCH[2]}"
            if ! secops_is_port_listening "${proxy_port}"; then
                secops_log "清除失效代理 ${var}=${val}"
                unset "${var}"
            fi
        fi
    done
}

secops_load_ports() {
    export SECOPS_HOST="${SECOPS_HOST:-127.0.0.1}"
    export SECOPS_PORT="${SECOPS_PORT:-8000}"
    export SECOPS_FRONTEND_HOST="${SECOPS_FRONTEND_HOST:-127.0.0.1}"
    export SECOPS_FRONTEND_PORT="${SECOPS_FRONTEND_PORT:-5173}"
}

secops_health_ok() {
    local port="${1:-8000}"
    curl -fsS --noproxy '*' "http://127.0.0.1:${port}/api/health" >/dev/null 2>&1
}

secops_frontend_ok() {
    local port="${1:-5173}"
    curl -fsS --noproxy '*' "http://127.0.0.1:${port}/ui/" >/dev/null 2>&1
}

secops_stop_pidfile() {
    local name="$1"
    local file="$2"
    local pid
    pid="$(secops_read_pid "${file}")"
    if [[ -z "${pid}" ]]; then
        secops_log "${name}: 未运行"
        rm -f "${file}"
        return 0
    fi
    if ! secops_is_alive "${pid}"; then
        secops_log "${name}: 进程 ${pid} 已不存在，清理 PID 文件"
        rm -f "${file}"
        return 0
    fi
    secops_log "${name}: 停止 PID ${pid} ..."
    kill "${pid}" 2>/dev/null || true
    local i
    for i in 1 2 3 4 5 6 7 8 9 10; do
        if ! secops_is_alive "${pid}"; then
            break
        fi
        sleep 0.3
    done
    if secops_is_alive "${pid}"; then
        kill -9 "${pid}" 2>/dev/null || true
    fi
    # 子进程（uvicorn reload / vite）
    pkill -P "${pid}" 2>/dev/null || true
    rm -f "${file}"
    secops_log "${name}: 已停止"
}
