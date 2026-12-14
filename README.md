# local-docs-mcp

言語処理系や各種ライブラリの公式ドキュメントを定期バッチ処理で収集・ベクトル化し、ローカルLLM（Strata）およびAIコーディングエージェント向けにMCP（Model Context Protocol）経由で提供するセルフホスト型ドキュメント検索基盤です。

## 特徴

- 外部の有料ドキュメントAPIに依存せず、ホスト上のStrataとDocker上のQdrantで動作します。
- Gitリポジトリを同期し、SHA-256で変更を検出して差分のみをベクトル化します。削除されたファイルのベクトルも削除します。
- MarkdownのH1〜H3見出しをメタデータとして保持し、コードフェンスを壊さずにチャンク化します。
- FastMCPのStreamable HTTPとstdioトランスポートを利用できます。

## アーキテクチャ

```text
Host: Strata (OpenAI互換Embedding API) / MCPクライアント
                          │
Docker Compose: mcp-server ─── Qdrant
                doc-indexer ──┘
                     │
                repos_cache
```

StrataはホストOS上で起動し、Dockerコンテナから到達できるOpenAI互換APIエンドポイントを公開してください。Qdrant、MCPサーバー、取り込みバッチはDocker Composeで実行します。

## セットアップ

### 前提条件

- DockerとDocker Compose
- ホスト上で稼働するStrataと、利用可能なEmbeddingモデル

### 環境変数

```bash
cp .env.example .env
```

`.env` の `STRATA_BASE_URL`、`STRATA_API_KEY`、`EMBEDDING_MODEL` を環境に合わせて設定します。`STRATA_BASE_URL` はDockerコンテナから到達可能なOpenAI互換APIのURL（通常は `/v1` まで）です。サンプルはMCPサーバーのポート（8000）と競合しないよう8001を使用しています。APIキーを必要としない場合は `STRATA_API_KEY` を空にできます。

### 取り込み対象

`config/sources.yaml` にGitリポジトリ、ドキュメントディレクトリ、バージョンを設定します。`branch` は省略できます。

```yaml
sources:
  - name: fastapi
    repo: https://github.com/fastapi/fastapi.git
    docs_dir: docs/en/docs
    version: latest
```

ソース名はQdrantのpayloadおよびキャッシュディレクトリに使われます。ソース追加後はインデックスバッチを再実行してください。

### 起動と初回インデックス

```bash
docker compose up -d qdrant mcp-server
docker compose run --rm doc-indexer
```

MCPサーバーは `http://localhost:8000/mcp` で待機します。ドキュメントの更新後も同じ `doc-indexer` コマンドを実行すると、変更分だけが反映されます。
QdrantとMCPのホスト側ポートはローカル接続に限定して公開され、データはDockerの名前付きボリュームに保存されます。

### 定期実行

`doc-indexer` は処理後に終了するワンショットサービスです。ホスト側のcronやlaunchdから実行してください。

```cron
0 3 * * * cd /path/to/context_vault && docker compose run --rm doc-indexer >> /var/log/local-docs-mcp.log 2>&1
```

## MCPクライアント接続

Streamable HTTP対応クライアントに次のサーバー設定を追加してください。

```json
{
  "mcpServers": {
    "local-docs": {
      "url": "http://localhost:8000/mcp"
    }
  }
}
```

FastMCPは `MCP_TRANSPORT=stdio` でstdioでも起動できます。ローカル実行時は環境変数を設定してから起動してください。

```bash
MCP_TRANSPORT=stdio python -m local_docs_mcp.server
```

HTTPで起動する場合:

```bash
python -m local_docs_mcp.server
```

### 提供ツール

- `list_libraries`: インデックス済みライブラリ名とバージョンの一覧を返します。
- `search_docs`: クエリをベクトル検索し、チャンク本文、ライブラリ、バージョン、ファイルパス、見出し階層、スコアを返します。`library` で絞り込み、`limit`（1〜50）で件数を指定できます。

## ディレクトリ構成

```text
config/sources.yaml
src/local_docs_mcp/
  config.py       # 環境変数と取り込み対象の読み込み
  indexer.py      # Git同期、差分検知、チャンク化、Qdrant登録
  server.py       # FastMCPツールとサーバー
docker-compose.yml
Dockerfile
```

## 開発・テスト

```bash
python -m pip install -e .
PYTHONPATH=src python -m unittest discover -s tests
```

## ライセンス

MIT License
