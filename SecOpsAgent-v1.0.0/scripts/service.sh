#!/usr/bin/env bash
set -euo pipefail

# SecOpsAgent 开发服务：后端 :8000 + 前端 Vite :5173
#
# 用法:
#   ./scripts/service.sh start|stop|restart|status|logs [backend|frontend|all]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_common.sh
source "${SCRIPT_DIR}/_common.sh"

PROJECT_DIR="${SECOPS_PROJECT_DIR}"
LOG_DIR="${SECOPS_LOG_DIR}"
PID_DIR="${SECOPS_PID_DIR}"
FRONTEND_DIR="${PROJECT_DIR}/frontend"

BACKEND_PID_FILE="${PID_DIR}/backend.pid"
FRONTEND_PID_FILE="${PID_DIR}/frontend.pid"
BACKEND_LOG="${LOG_DIR}/backend.log"
FRONTEND_LOG="${LOG_DIR}/frontend.log"

ACTION=""
TARGET="all"

usage() {
    cat <<EOF
SecOpsAgent 开发服务（后端 :8000 + 前端 :5173）

用法:
  ./scripts/service.sh {start|stop|restart|status|logs} [backend|frontend|all]

示例:
  ./scripts/service.sh start all
  ./scripts/service.sh status
  ./scripts/service.sh logs backend

环境变量:
  SECOPS_HOST / SECOPS_PORT                 默认 127.0.0.1 / 8000
  SECOPS_FRONTEND_HOST / SECOPS_FRONTEND_PORT 默认 127.0.0.1 / 5173
  SECOPS_RELOAD=0                           关闭后端热重载

访问:
  前端 http://127.0.0.1:5173/ui/
  健康检查 http://127.0.0.1:8000/api/health
  部署文档 docs/deploy.md
EOF
}

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            start|stop|restart|status|logs)
                ACTION="$1"
                shift
                ;;
            backend|frontend|all)
                TARGET="$1"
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

start_backend() {
    secops_ensure_runtime_dirs
    secops_ensure_env_file
    secops_load_ports
    secops_strip_dead_local_proxy
    secops_activate_venv

    local pid
    pid="$(secops_read_pid "${BACKEND_PID_FILE}")"
    if secops_is_alive "${pid}"; then
        secops_log "后端已在运行（PID ${pid}）"
        return 0
    fi
    rm -f "${BACKEND_PID_FILE}"

    if secops_is_port_listening "${SECOPS_PORT}" "127.0.0.1"; then
        secops_error "端口 ${SECOPS_PORT} 已被占用"
        return 1
    fi

    # shellcheck disable=SC1091
    source "${SECOPS_VENV}/bin/activate"
    export SECOPS_HOST SECOPS_PORT
    export SECOPS_RELOAD="${SECOPS_RELOAD:-1}"
    export SECOPS_ENV="${SECOPS_ENV:-development}"

    secops_log "启动后端 ${SECOPS_HOST}:${SECOPS_PORT} ..."
    cd "${PROJECT_DIR}"
    nohup python main.py >>"${BACKEND_LOG}" 2>&1 &
    echo $! >"${BACKEND_PID_FILE}"
    pid="$(secops_read_pid "${BACKEND_PID_FILE}")"
    secops_log "后端 PID ${pid}，日志: ${BACKEND_LOG}"

    local waited=0
    while [[ ${waited} -lt 40 ]]; do
        sleep 1
        waited=$((waited + 1))
        if secops_health_ok "${SECOPS_PORT}"; then
            secops_log "后端就绪: http://127.0.0.1:${SECOPS_PORT}/api/health"
            return 0
        fi
        if ! secops_is_alive "${pid}"; then
            secops_error "后端启动失败，见 ${BACKEND_LOG}"
            rm -f "${BACKEND_PID_FILE}"
            return 1
        fi
    done
    secops_error "后端启动超时，见 ${BACKEND_LOG}"
    return 1
}

start_frontend() {
    secops_ensure_runtime_dirs
    secops_load_ports
    secops_check_command npm "需要 Node.js / npm"

    local pid
    pid="$(secops_read_pid "${FRONTEND_PID_FILE}")"
    if secops_is_alive "${pid}"; then
        secops_log "前端已在运行（PID ${pid}）"
        return 0
    fi
    rm -f "${FRONTEND_PID_FILE}"

    if secops_is_port_listening "${SECOPS_FRONTEND_PORT}" "127.0.0.1"; then
        secops_error "端口 ${SECOPS_FRONTEND_PORT} 已被占用"
        return 1
    fi

    cd "${FRONTEND_DIR}"
    if [[ ! -d node_modules ]]; then
        secops_log "安装前端依赖..."
        npm install
    fi

    secops_log "启动前端 ${SECOPS_FRONTEND_HOST}:${SECOPS_FRONTEND_PORT} ..."
    nohup npm run dev -- --host "${SECOPS_FRONTEND_HOST}" --port "${SECOPS_FRONTEND_PORT}" --strictPort \
        >>"${FRONTEND_LOG}" 2>&1 &
    echo $! >"${FRONTEND_PID_FILE}"
    pid="$(secops_read_pid "${FRONTEND_PID_FILE}")"
    secops_log "前端 PID ${pid}，日志: ${FRONTEND_LOG}"

    local waited=0
    while [[ ${waited} -lt 40 ]]; do
        sleep 1
        waited=$((waited + 1))
        if secops_frontend_ok "${SECOPS_FRONTEND_PORT}"; then
            secops_log "前端就绪: http://127.0.0.1:${SECOPS_FRONTEND_PORT}/ui/"
            return 0
        fi
        if ! secops_is_alive "${pid}"; then
            secops_error "前端启动失败，见 ${FRONTEND_LOG}"
            rm -f "${FRONTEND_PID_FILE}"
            return 1
        fi
    done
    secops_error "前端启动超时，见 ${FRONTEND_LOG}"
    return 1
}

stop_backend() { secops_stop_pidfile "后端" "${BACKEND_PID_FILE}"; }
stop_frontend() { secops_stop_pidfile "前端" "${FRONTEND_PID_FILE}"; }

cmd_status() {
    secops_load_ports
    local pid
    pid="$(secops_read_pid "${BACKEND_PID_FILE}")"
    if secops_is_alive "${pid}" && secops_health_ok "${SECOPS_PORT}"; then
        secops_log "后端: 运行中（PID ${pid}）| http://127.0.0.1:${SECOPS_PORT}/api/health"
    elif secops_is_alive "${pid}"; then
        secops_log "后端: 进程在、健康检查失败（PID ${pid}）"
    else
        secops_log "后端: 未运行 | http://127.0.0.1:${SECOPS_PORT}"
    fi

    pid="$(secops_read_pid "${FRONTEND_PID_FILE}")"
    if secops_is_alive "${pid}" && secops_frontend_ok "${SECOPS_FRONTEND_PORT}"; then
        secops_log "前端: 运行中（PID ${pid}）| http://127.0.0.1:${SECOPS_FRONTEND_PORT}/ui/"
    elif secops_is_alive "${pid}"; then
        secops_log "前端: 进程在、页面未就绪（PID ${pid}）"
    else
        secops_log "前端: 未运行 | http://127.0.0.1:${SECOPS_FRONTEND_PORT}/ui/"
    fi
    secops_log "数据库: ${SECOPS_DATA_DIR}/secops.db"
}

cmd_logs() {
    mkdir -p "${LOG_DIR}"
    case "${TARGET}" in
        backend)  touch "${BACKEND_LOG}";  tail -n 80 -f "${BACKEND_LOG}" ;;
        frontend) touch "${FRONTEND_LOG}"; tail -n 80 -f "${FRONTEND_LOG}" ;;
        *)
            touch "${BACKEND_LOG}" "${FRONTEND_LOG}"
            tail -n 40 -f "${BACKEND_LOG}" "${FRONTEND_LOG}"
            ;;
    esac
}

main() {
    parse_args "$@"
    case "${ACTION}" in
        start)
            case "${TARGET}" in
                backend)  start_backend ;;
                frontend) start_frontend ;;
                all)      start_backend; start_frontend; cmd_status ;;
            esac
            ;;
        stop)
            case "${TARGET}" in
                backend)  stop_backend ;;
                frontend) stop_frontend ;;
                all)      stop_frontend; stop_backend ;;
            esac
            ;;
        restart)
            case "${TARGET}" in
                backend)  stop_backend; start_backend ;;
                frontend) stop_frontend; start_frontend ;;
                all)      stop_frontend; stop_backend; start_backend; start_frontend; cmd_status ;;
            esac
            ;;
        status) cmd_status ;;
        logs)   cmd_logs ;;
    esac
}

main "$@"
