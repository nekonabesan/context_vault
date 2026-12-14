# local-docs-mcp

言語処理系や各種ライブラリの公式ドキュメントを定期バッチ処理で収集・ベクトル化し、ローカルLLM（Strata）およびAIコーディングエージェント向けにMCP（Model Context Protocol）経由で提供するセルフホスト型ドキュメント検索基盤です。

## 特徴

- **完全ローカル・無償運用**: 外部の有料ドキュメントAPIに依存せず、ホスト上の **Strata** と Docker上の **Qdrant** だけで完結します。
- **差分更新バッチ（Ingestion）**: GitHubリポジトリ等から公式ドキュメントを同期し、SHA-256ハッシュで差分検知を行うことで、変更・削除されたファイルのみを効率的にベクトル化・更新します。
- **構造を保ったチャンキング**: Markdownの見出し階層（`H1`〜`H3`）とコードブロックの構造を維持したまま分割し、出典パスやバージョン情報とともに検索できます。
- **FastMCPによる標準準拠の提供**: `Streamable HTTP`（および `stdio`）に対応したMCPサーバーとして動作し、各種AIエージェントやローカルLLMクライアントから最新仕様を直接参照できます。

## アーキテクチャ

```text
[Host Machine]
 ├── Strata (LLM / Embedding Engine) <───┐ (host.docker.internal)
 └── AI Coding Agent / MCP Client        │
       │ (HTTP / MCP)                    │
       ▼                                 │
[Docker Compose]                         │
 ├── mcp-server (FastMCP) ───────────────┼──► [Qdrant (Vector DB)]
 └── doc-indexer (Batch Pipeline) ───────┘         ▲
       │ (git pull / parse / chunk)                │
       ▼                                           │
 [repos_cache (Volume)] ───────────────────────────┘
```

- **ホストマシン**: GPUアクセラレーションを最大限に活かすため、**Strata** はホストOS上でネイティブ稼働させます。
- **Dockerコンテナ**: **Qdrant**、**doc-indexer**（バッチ処理）、**mcp-server**（FastMCP）をコンテナ化し、環境の再現性とデータ永続化を担保します。

## ディレクトリ構成

```text
local-docs-mcp/
├── config/
│   └── sources.yaml          # 取り込み対象の公式ドキュメント定義
├── src/
│   └── local_docs_mcp/
│       ├── __init__.py
│       ├── config.py         # 環境変数・設定管理
│       ├── indexer.py        # ドキュメント取得・差分検知・Vector DB登録バッチ
│       └── server.py         # FastMCPサーバー本体
├── qdrant_data/              # Qdrant永続化データ（Git管理外）
├── repos_cache/              # クローンしたリポジトリキャッシュ（Git管理外）
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── README.md
```

## セットアップ

### 1. 前提条件

- Docker / Docker Compose
- ホストマシン上で **Strata** が起動しており、OpenAI互換エンドポイント（Embeddingモデル）が利用可能であること

### 2. 環境変数の設定

```bash
cp .env.example .env
```

`.env` を編集し、ホスト上のStrataの接続先と使用モデルを指定します。

```env
QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=official_docs

STRATA_BASE_URL=http://docker.internal
STRATA_API_KEY=your-api-key
EMBEDDING_MODEL=your-embedding-model
```

### 3. 取り込み対象ドキュメントの設定

`config/sources.yaml` に取得したい公式ドキュメントのリポジトリ情報を記述します。

```yaml
sources:
  - name: fastapi
    repo: https://github.com
    docs_dir: docs/en/docs
    version: latest

  - name: langgraph
    repo: https://github.com
    docs_dir: docs/docs
    version: latest
```

### 4. コンテナの起動と初回インデックス作成

```bash
# Qdrant と MCPサーバーをバックグラウンド起動
docker compose up -d qdrant mcp-server

# 初回ドキュメント取り込みバッチを実行
docker compose run --rm doc-indexer
```

## 定期バッチ実行（自動更新）

`doc-indexer` はワンショット実行（処理完了後に自動終了）として設計されています。ホスト側の `cron` または `launchd` で定期実行することを推奨します。

**cron 設定例（毎日午前3時に差分更新を実行）:**

```cron
0 3 * * * cd /path/to/local-docs-mcp && docker compose run --rm doc-indexer >> /var/log/local-docs-mcp.log 2>&1
```

## MCPクライアントからの接続設定

MCPサーバーはデフォルトで `http://localhost:8000/mcp` で待機します。お使いのMCPクライアント設定ファイルに以下を追加してください。

```json
{
  "mcpServers": {
    "local-docs": {
      "url": "http://localhost:8000/mcp"
    }
  }
}
```

### 提供ツール（Tools）

- `list_libraries`: インデックス済みのライブラリ名・バージョン一覧を取得します。
- `search_docs`: ライブラリ名やクエリを指定し、関連する公式ドキュメントのチャンクとメタデータ（見出し階層・ファイルパス）を検索します。

## 技術スタック

- **Language**: Python 3.11+
- **MCP Framework**: FastMCP
- **Vector Database**: Qdrant
- **LLM / Embedding Runtime**: Strata (OpenAI-compatible API)
- **Text Processing**: LangChain Text Splitters, GitPython, MarkItDown

## ライセンス

MIT License
