#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
ENV_FILE="${PROJECT_ROOT}/container_arm/.env"

# .env から BACKEND_PORT を取得（未定義時は 38080）
BACKEND_PORT="38080"
if [[ -f "${ENV_FILE}" ]]; then
    PORT_VAL=$(grep -E '^BACKEND_PORT=' "${ENV_FILE}" | tail -n 1 | cut -d '=' -f 2- | tr -d '"' | tr -d "'" || true)
    BACKEND_PORT="${PORT_VAL:-38080}"
fi

BASE_URL="http://localhost:${BACKEND_PORT}"
SEARCH_QUERY="${1:-ValidationError}"
POLL_INTERVAL_SEC="${POLL_INTERVAL_SEC:-5}"

echo "=== 1. ヘルスチェック (${BASE_URL}/health) ==="
curl -fsS "${BASE_URL}/health"
echo ""

# 投入前の最新ジョブIDを取得（今回のバッチで追加されたジョブだけを正確に追跡するため）
BEFORE_MAX_ID=$(curl -fsS "${BASE_URL}/jobs?limit=1" | python3 -c 'import sys, json; data=json.load(sys.stdin); print(data[0]["id"] if data else 0)')

echo "=== 2. ドキュメント取り込みジョブ投入 (POST /sync) ==="
SYNC_RES=$(curl -fsS -X POST "${BASE_URL}/sync")
echo "Response: ${SYNC_RES}"

TOTAL_QUEUED=$(python3 -c 'import sys, json; data=json.load(sys.stdin); print(len(data.get("queued_libraries", [])))' <<< "${SYNC_RES}")
echo "投入されたライブラリ数: ${TOTAL_QUEUED} 件"

if [[ "${TOTAL_QUEUED}" -eq 0 ]]; then
    echo "警告: 取り込み対象のライブラリが 0 件です。source.txt の定義を確認してください。"
    exit 0
fi

JOBS_LIMIT=$((TOTAL_QUEUED + 20))
START_EPOCH=$(date +%s)

echo "=== 3. 全ジョブ完了待機 (タイムアウトなし) ==="
while true; do
    NOW_EPOCH=$(date +%s)
    ELAPSED=$((NOW_EPOCH - START_EPOCH))

    JOBS_JSON=$(curl -fsS "${BASE_URL}/jobs?limit=${JOBS_LIMIT}")

    # BEFORE_MAX_ID より大きい ID のジョブ（＝今回のバッチ分）のみを集計
    STATUS_LINE=$(python3 -c '
import sys, json
before_id = int(sys.argv[1])
data = [j for j in json.load(sys.stdin) if j["id"] > before_id]
running = [j["library_name"] for j in data if j["status"] == "RUNNING"]
done = sum(1 for j in data if j["status"] in ("SUCCESS", "FAILED", "ERROR"))
failed = [j["library_name"] for j in data if j["status"] in ("FAILED", "ERROR")]
print(f"{len(running)}|{done}|{len(failed)}|{",".join(running)}|{",".join(failed)}")
' "${BEFORE_MAX_ID}" <<< "${JOBS_JSON}")

    IFS='|' read -r RUNNING_COUNT DONE_COUNT FAILED_COUNT RUNNING_NAMES FAILED_NAMES <<< "${STATUS_LINE}"

    if [[ "${RUNNING_COUNT}" -eq 0 && "${DONE_COUNT}" -ge "${TOTAL_QUEUED}" ]]; then
        echo "全ジョブ完了 (経過時間: ${ELAPSED}秒 / 成功: $((DONE_COUNT - FAILED_COUNT))件, 失敗: ${FAILED_COUNT}件)"
        if [[ "${FAILED_COUNT}" -gt 0 ]]; then
            echo "失敗したライブラリ: ${FAILED_NAMES}"
        fi
        echo "最新ジョブ詳細:"
        python3 -c '
import sys, json
before_id = int(sys.argv[1])
data = [j for j in json.load(sys.stdin) if j["id"] > before_id]
print(json.dumps(data, indent=2, ensure_ascii=False))
' "${BEFORE_MAX_ID}" <<< "${JOBS_JSON}"
        break
    fi

    CURRENT_TARGET="${RUNNING_NAMES:-キュー待機中}"
    echo "  [${ELAPSED}s経過] 完了: ${DONE_COUNT}/${TOTAL_QUEUED} 件 | 処理中: ${CURRENT_TARGET}"
    sleep "${POLL_INTERVAL_SEC}"
done

echo "=== 4. 登録済みライブラリ・チャンク数確認 (GET /libraries) ==="
curl -fsS "${BASE_URL}/libraries" | python3 -m json.tool

echo "=== 5. ベクトル検索テスト (POST /search, query='${SEARCH_QUERY}') ==="
curl -fsS -X POST "${BASE_URL}/search" \
    -H "Content-Type: application/json" \
    -d "{\"query\": \"${SEARCH_QUERY}\", \"limit\": 3}" | python3 -m json.tool
