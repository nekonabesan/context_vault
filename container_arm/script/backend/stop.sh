#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
PID_FILE="${SCRIPT_DIR}/.backend.pid"
ENV_FILE="${PROJECT_ROOT}/container_arm/.env"

# .env から BACKEND_PORT を取得（未定義時は 38080）
BACKEND_PORT="${BACKEND_PORT:-38080}"
if [[ -f "${ENV_FILE}" ]]; then
    PORT_VAL=$(grep -E '^BACKEND_PORT=' "${ENV_FILE}" | tail -n 1 | cut -d '=' -f 2- | tr -d '"' | tr -d "'" || true)
    BACKEND_PORT="${PORT_VAL:-${BACKEND_PORT}}"
fi

if [[ -f "${PID_FILE}" ]]; then
    PID="$(cat "${PID_FILE}")"
    if [[ -n "${PID}" ]] && kill -0 "${PID}" 2>/dev/null; then
        echo "Backend を停止しています (PID: ${PID})..."
        kill -TERM "${PID}"

        for _ in {1..20}; do
            kill -0 "${PID}" 2>/dev/null || break
            sleep 0.5
        done

        if kill -0 "${PID}" 2>/dev/null; then
            echo "応答がないため強制終了します (PID: ${PID})..."
            kill -KILL "${PID}" || true
        fi
        echo "Backend を停止しました。"
    fi
    rm -f "${PID_FILE}"
else
    EXISTING_PIDS="$(lsof -tiTCP:"${BACKEND_PORT}" -sTCP:LISTEN 2>/dev/null || true)"
    if [[ -n "${EXISTING_PIDS}" ]]; then
        echo "ポート ${BACKEND_PORT} を使用中のプロセスを停止します (PID: ${EXISTING_PIDS})..."
        echo "${EXISTING_PIDS}" | xargs kill -TERM 2>/dev/null || true
        sleep 1
    else
        echo "稼働中の Backend は見つかりませんでした。"
    fi
fi
