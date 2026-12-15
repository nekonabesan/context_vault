FROM python:3.12-slim

# uv のインストール
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# git（リポジトリ取得用）とビルドに必要な最小限のパッケージを導入
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 環境変数設定（バイトコードコンパイル有効化・リンクモード指定）
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

# 依存関係定義を先にコピーしてキャッシュを効かせる
COPY backend/pyproject.toml ./
# uv.lock が存在する場合は一緒にコピー（存在しなくてもエラーにしない）
COPY backend/uv.lock* ./

# 依存パッケージのみインストール（プロジェクト本体はまだコピーしない）
RUN uv sync --no-install-project --no-dev

# ソースコード・設定・マイグレーションファイルをコピー
COPY backend/src ./src
COPY backend/alembic.ini* ./
COPY backend/alembic* ./alembic/

# プロジェクト本体を同期
RUN uv sync --no-dev

EXPOSE 8080

CMD ["uv", "run", "uvicorn", "context_vault.main:app", "--host", "0.0.0.0", "--port", "8080"]
