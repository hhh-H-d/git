#!/usr/bin/env bash
# 打包 SecOpsAgent 源码发布包到 release/
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_common.sh
source "${SCRIPT_DIR}/_common.sh"

ROOT="${SECOPS_PROJECT_DIR}"
VERSION="$(tr -d '[:space:]' <"${ROOT}/VERSION")"
NAME="SecOpsAgent-v${VERSION}"
OUT_DIR="${ROOT}/release"
STAGE="${OUT_DIR}/.stage/${NAME}"
ZIP="${OUT_DIR}/${NAME}.zip"
CHECKSUM="${OUT_DIR}/${NAME}.sha256"

FSCAN_UNIX="${ROOT}/bin/fscan"
FSCAN_WIN="${ROOT}/bin/fscan.exe"

if [[ ! -f "${FSCAN_UNIX}" && ! -f "${FSCAN_WIN}" ]]; then
    secops_error "缺少 bin/fscan（或 bin/fscan.exe）。发布包必须内置扫描组件。"
    secops_error "请将可执行文件命名为精确的 bin/fscan，不要使用 fscan_1.8.x 等带版本号的文件名。"
    exit 1
fi

rm -rf "${OUT_DIR}/.stage"
mkdir -p "${STAGE}" "${OUT_DIR}"

secops_log "打包 ${NAME}（含 bin/fscan，排除学生作品/产品介绍文档）..."

# 用 rsync 排除运行时与依赖；保留源码、部署文档与 fscan
rsync -a \
  --exclude '.git/' \
  --exclude '.venv/' \
  --exclude 'frontend/node_modules/' \
  --exclude 'frontend/dist/' \
  --exclude '__pycache__/' \
  --exclude '*.py[cod]' \
  --exclude '.pytest_cache/' \
  --exclude 'logs/' \
  --exclude '.pids/' \
  --exclude 'data/secops.db' \
  --exclude 'data/secops.db-*' \
  --exclude 'data/artifacts/' \
  --exclude 'data/workspaces/' \
  --exclude 'release/' \
  --exclude '.DS_Store' \
  --exclude '.env' \
  --exclude '.README.md.baiduyun.uploading.cfg' \
  --exclude '*.baiduyun.uploading.cfg' \
  --exclude 'bin/afrog' \
  --exclude 'bin/afrog.exe' \
  --exclude 'docs/学生作品/' \
  --exclude 'docs/产品介绍/' \
  --exclude 'reports/' \
  "${ROOT}/" "${STAGE}/"

# 确保空目录占位
mkdir -p "${STAGE}/data/artifacts" "${STAGE}/data/workspaces" "${STAGE}/logs" "${STAGE}/.pids"
printf '%s\n' '# 运行时数据目录（发布包内为空）' >"${STAGE}/data/.gitkeep"

# 写入发布元数据
{
  echo "name=SecOpsAgent"
  echo "version=${VERSION}"
  echo "built_at=$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  echo "includes_fscan=yes"
  echo "notes=See CHANGELOG.md and docs/deploy.md"
} >"${STAGE}/RELEASE.txt"

# Unix 下保证可执行位
if [[ -f "${STAGE}/bin/fscan" ]]; then
    chmod +x "${STAGE}/bin/fscan"
fi

rm -f "${ZIP}"
(
  cd "${OUT_DIR}/.stage"
  zip -qry "${ZIP}" "${NAME}"
)

(
  cd "${OUT_DIR}"
  shasum -a 256 "$(basename "${ZIP}")" >"$(basename "${CHECKSUM}")"
)

rm -rf "${OUT_DIR}/.stage"

secops_log "完成:"
secops_log "  ${ZIP}"
secops_log "  ${CHECKSUM}"
ls -lh "${ZIP}" "${CHECKSUM}"
