#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
MCP_DIR="${PROJECT_ROOT}/mcp"
PID_FILE="${MCP_DIR}/run/mcp.pid"

if [[ ! -f "${PID_FILE}" ]]; then
    echo "[MCP] PID ファイルが存在しません。サーバーは停止しています。"
    exit 0
fi

PID="$(cat "${PID_FILE}")"

if ! kill -0 "${PID}" 2>/dev/null; then
    echo "[MCP] プロセス (PID: ${PID}) はすでに終了しています。PID ファイルを削除します。"
    rm -f "${PID_FILE}"
    exit 0
fi

echo "[MCP] サーバーを停止しています (PID: ${PID})..."
kill -TERM "${PID}"

# 最大10秒間、グレースフル終了を待機
for _ in {1..20}; do
    if ! kill -0 "${PID}" 2>/dev/null; then
        rm -f "${PID_FILE}"
        echo "[MCP] 停止完了"
        exit 0
    fi
    sleep 0.5
done

echo "[MCP] 応答がないため強制終了します (SIGKILL)..."
kill -KILL "${PID}" 2>/dev/null || true
rm -f "${PID_FILE}"
echo "[MCP] 強制停止完了"
