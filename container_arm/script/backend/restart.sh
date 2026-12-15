#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
BACKEND_DIR="${PROJECT_ROOT}/backend"
VENV_DIR="${BACKEND_DIR}/.venv"
PID_FILE="${SCRIPT_DIR}/.backend.pid"
LOG_FILE="${SCRIPT_DIR}/backend.log"

# 1. まず既存サービスを停止
"${SCRIPT_DIR}/stop.sh"

echo "=== [context_vault] Backend サービスを起動します ==="

# 仮想環境の存在確認
if [[ ! -d "${VENV_DIR}" ]]; then
    echo "エラー: 仮想環境 (${VENV_DIR}) が見つかりません。先に install.sh を実行してください。" >&2
    exit 1
fi

# 環境変数ファイルの読み込み（container_arm/.env を優先し、次に backend/.env を参照）
set -a
if [[ -f "${PROJECT_ROOT}/container_arm/.env" ]]; then
    # shellcheck disable=SC1091
    source "${PROJECT_ROOT}/container_arm/.env"
elif [[ -f "${BACKEND_DIR}/.env" ]]; then
    # shellcheck disable=SC1091
    source "${BACKEND_DIR}/.env"
fi
set +a

# ホスト実行用のデフォルト接続先（.env 未指定時のフォールバック）
export BACKEND_HOST="${BACKEND_HOST:-0.0.0.0}"
export BACKEND_PORT="${BACKEND_PORT:-38080}"
export DATABASE_URL="${DATABASE_URL:-postgresql+asyncpg://${POSTGRES_USER:-context_vault}:${POSTGRES_PASSWORD:-changeme_secret_password}@localhost:${POSTGRES_PORT:-35432}/${POSTGRES_DB:-context_vault}}"
export QDRANT_URL="${QDRANT_URL:-http://localhost:${QDRANT_PORT:-36333}}"
export PYTHONPATH="${BACKEND_DIR}/src"

cd "${BACKEND_DIR}"

# バックグラウンドで Uvicorn (FastAPI) を起動
nohup env UV_PROJECT_ENVIRONMENT="${VENV_DIR}" uv run uvicorn context_vault.main:app \
    --host "${BACKEND_HOST}" \
    --port "${BACKEND_PORT}" \
    >> "${LOG_FILE}" 2>&1 &

NEW_PID=$!
echo "${NEW_PID}" > "${PID_FILE}"

# 起動直後のクラッシュ検知（1秒待機して生存確認）
sleep 1
if kill -0 "${NEW_PID}" 2>/dev/null; then
    echo "Backend サービスが起動しました。"
    echo "  PID      : ${NEW_PID}"
    echo "  Endpoint : http://localhost:${BACKEND_PORT}"
    echo "  Log File : ${LOG_FILE}"
else
    echo "エラー: Backend サービスの起動に失敗しました。ログを確認してください:" >&2
    tail -n 20 "${LOG_FILE}" >&2 || true
    rm -f "${PID_FILE}"
    exit 1
fi
