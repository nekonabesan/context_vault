#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
MCP_DIR="${PROJECT_ROOT}/mcp"
VENV_BIN="${MCP_DIR}/.venv/bin"
PID_FILE="${MCP_DIR}/run/mcp.pid"
LOG_FILE="${MCP_DIR}/logs/mcp.log"

mkdir -p "${MCP_DIR}/run" "${MCP_DIR}/logs"

# 多重起動チェック
if [[ -f "${PID_FILE}" ]]; then
    OLD_PID="$(cat "${PID_FILE}")"
    if kill -0 "${OLD_PID}" 2>/dev/null; then
        echo "[MCP] すでに稼働中です (PID: ${OLD_PID})"
        exit 0
    else
        echo "[MCP] 古い PID ファイルを削除します (PID: ${OLD_PID})"
        rm -f "${PID_FILE}"
    fi
fi

if [[ ! -x "${VENV_BIN}/python" ]]; then
    echo "Error: ${VENV_BIN}/python が見つかりません。先に install.sh を実行してください。" >&2
    exit 1
fi

# プロジェクトルートの .env があれば環境変数として読み込み
if [[ -f "${PROJECT_ROOT}/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "${PROJECT_ROOT}/.env"
    set +a
fi

cd "${MCP_DIR}"

echo "[MCP] サーバーを起動します..."
nohup "${VENV_BIN}/python" -m context_vault_mcp.server >> "${LOG_FILE}" 2>&1 &
NEW_PID=$!
echo "${NEW_PID}" > "${PID_FILE}"

# 起動直後のクラッシュ確認（1秒待機）
sleep 1
if kill -0 "${NEW_PID}" 2>/dev/null; then
    echo "[MCP] 起動完了 (PID: ${NEW_PID}, Log: ${LOG_FILE})"
else
    echo "Error: [MCP] 起動に失敗しました。ログを確認してください: ${LOG_FILE}" >&2
    rm -f "${PID_FILE}"
    exit 1
fi
