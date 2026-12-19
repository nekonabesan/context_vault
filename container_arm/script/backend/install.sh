#!/usr/bin/env bash
set -euo pipefail

# パス解決（どこから実行しても正しく動作するようにする）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
BACKEND_DIR="${PROJECT_ROOT}/backend"
VENV_DIR="${BACKEND_DIR}/.venv"

echo "=== [context_vault] Backend 初期化を開始します ==="
echo "Project Root : ${PROJECT_ROOT}"
echo "Backend Dir  : ${BACKEND_DIR}"
echo "Venv Dir     : ${VENV_DIR}"

# uv コマンドの存在確認
if ! command -v uv >/dev/null 2>&1; then
    echo "エラー: 'uv' コマンドが見つかりません。先に uv をインストールしてください。" >&2
    echo "例: curl -LsSf https://astral.sh | sh" >&2
    exit 1
fi

# pyproject.toml の存在確認
if [[ ! -f "${BACKEND_DIR}/pyproject.toml" ]]; then
    echo "エラー: ${BACKEND_DIR}/pyproject.toml が見つかりません。" >&2
    exit 1
fi

cd "${BACKEND_DIR}"

# backend/.venv に依存パッケージを同期（ロックファイルがなければ自動生成）
echo "uv sync を実行して backend/.venv を構築中..."
UV_PROJECT_ENVIRONMENT="${VENV_DIR}" uv sync

echo "=== Backend 初期化が完了しました ==="
echo "仮想環境パス: ${VENV_DIR}"
