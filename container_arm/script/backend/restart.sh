#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
BACKEND_DIR="${PROJECT_ROOT}/backend"
VENV_DIR="${BACKEND_DIR}/.venv"
PID_FILE="${SCRIPT_DIR}/.backend.pid"
ENV_FILE="${PROJECT_ROOT}/container_arm/.env"

# 1. 起動中であれば停止
"${SCRIPT_DIR}/stop.sh"

# 2. 仮想環境チェック
if [[ ! -x "${VENV_DIR}/bin/uvicorn" ]]; then
    echo "エラー: ${VENV_DIR} が見つかりません。先に install.sh を実行してください。" >&2
    exit 1
fi

# 3. ポート番号のみ .env から取得（未定義時は 38080）
BACKEND_PORT="38080"
if [[ -f "${ENV_FILE}" ]]; then
    PORT_VAL=$(grep -E '^BACKEND_PORT=' "${ENV_FILE}" | tail -n 1 | cut -d '=' -f 2- | tr -d '"' | tr -d "'" || true)
    BACKEND_PORT="${PORT_VAL:-38080}"
fi

# 4. バックグラウンド起動
cd "${BACKEND_DIR}"
nohup "${VENV_DIR}/bin/uvicorn" context_vault.server:app \
    --host 0.0.0.0 \
    --port "${BACKEND_PORT}" \
    > /dev/null 2>&1 &

NEW_PID=$!
echo "${NEW_PID}" > "${PID_FILE}"

# 5. 起動確認
sleep 1
if kill -0 "${NEW_PID}" 2>/dev/null; then
    echo "Backend を起動しました (PID: ${NEW_PID}, http://localhost:${BACKEND_PORT})"
else
    echo "エラー: Backend の起動に失敗しました。${PROJECT_ROOT}/logs/backend.log を確認してください。" >&2
    rm -f "${PID_FILE}"
    exit 1
fi
