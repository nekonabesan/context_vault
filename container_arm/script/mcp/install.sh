#!/usr/bin/env bash
export PATH="${HOME}/.local/bin:${HOME}/.cargo/bin:/opt/homebrew/bin:${PATH}"

set -euo pipefail

# パス解決（スクリプト位置からリポジトリルートを特定）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
MCP_DIR="${PROJECT_ROOT}/mcp"

echo "=== [MCP] 環境初期化を開始します ==="

if ! command -v uv >/dev/null 2>&1; then
    echo "Error: 'uv' コマンドが見つかりません。インストール後に再実行してください。" >&2
    exit 1
fi

cd "${MCP_DIR}"

# 必要なディレクトリの作成
mkdir -p logs run

# uv による仮想環境構築および依存パッケージ同期（dev グループ含む）
echo "-> uv sync を実行中 (${MCP_DIR})..."
uv sync

echo "=== [MCP] 環境初期化が完了しました ==="
