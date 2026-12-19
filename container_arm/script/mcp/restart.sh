#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== [MCP] サーバーを再起動します ==="
"${SCRIPT_DIR}/stop.sh"
"${SCRIPT_DIR}/start.sh"
