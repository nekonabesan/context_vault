#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="${SCRIPT_DIR}/.backend.pid"
BACKEND_PORT="${BACKEND_PORT:-38080}"

echo "=== [context_vault] Backend サービスを停止します ==="

if [[ -f "${PID_FILE}" ]]; then
    PID="$(cat "${PID_FILE}")"
    if [[ -n "${PID}" ]] && kill -0 "${PID}" 2>/dev/null; then
        echo "PID ${PID} に停止シグナル (SIGTERM) を送信しています..."
        kill -TERM "${PID}"

        # 最大10秒間グレースフル停止を待機
        for _ in {1..20}; do
            if ! kill -0 "${PID}" 2>/dev/null; then
                break
            fi
            sleep 0.5
        done

        # まだ生きている場合は強制終了
        if kill -0 "${PID}" 2>/dev/null; then
            echo "応答がないため強制終了 (SIGKILL) します (PID: ${PID})..."
            kill -KILL "${PID}" || true
        fi
        echo "プロセス (PID: ${PID}) を停止しました。"
    else
        echo "PIDファイルは存在しましたが、プロセス (PID: ${PID}) は既に停止しています。"
    fi
    rm -f "${PID_FILE}"
else
    # PIDファイルがない場合でも、対象ポートを掴んでいるuvicornプロセスがあれば警告表示
    EXISTING_PIDS="$(lsof -tiTCP:"${BACKEND_PORT}" -sTCP:LISTEN 2>/dev/null || true)"
    if [[ -n "${EXISTING_PIDS}" ]]; then
        echo "警告: PIDファイルはありませんが、ポート ${BACKEND_PORT} を使用中のプロセスが見つかりました (PID: ${EXISTING_PIDS})。"
        echo "${EXISTING_PIDS}" | xargs kill -TERM 2>/dev/null || true
        sleep 1
        echo "ポート ${BACKEND_PORT} のプロセスを停止しました。"
    else
        echo "稼働中の Backend サービスは見つかりませんでした。"
    fi
fi

echo "=== Backend 停止処理完了 ==="
