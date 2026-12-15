.PHONY: \
	build build-clean start stop restart logs \
	backend-install backend-start backend-stop backend-restart backend-logs \
	test migrate revision upgrade downgrade \
	alembic-current alembic-history init-migration purge-data \
	mcp-shell mcp-test mcp-test-file

MIGRATION_MSG ?= auto_migration
TEST_PATH ?= tests/

# パス定義（Makefile は container_arm/ に配置される前提）
PROJECT_ROOT := $(abspath ..)
BACKEND_DIR := $(PROJECT_ROOT)/backend
BACKEND_VENV := $(BACKEND_DIR)/.venv
SCRIPT_DIR := $(abspath script/backend)
ENV_FILE := $(abspath .env)

# Context Vault 専用 Compose Project
COMPOSE := $(shell (docker compose version >/dev/null 2>&1 && echo "docker compose -p context_vault_arm") || (docker-compose --version >/dev/null 2>&1 && echo "docker-compose -p context_vault_arm") || echo "docker-compose -p context_vault_arm")

# ホスト側 Backend コマンド実行用ラッパー（.env があれば読み込んで backend/.venv の uv を実行）
define RUN_BACKEND
	@set -a; \
	[ -f "$(ENV_FILE)" ] && . "$(ENV_FILE)"; \
	set +a; \
	export DATABASE_URL="$${DATABASE_URL:-postgresql+asyncpg://$${POSTGRES_USER:-context_vault}:$${POSTGRES_PASSWORD:-changeme_secret_password}@localhost:$${POSTGRES_PORT:-35432}/$${POSTGRES_DB:-context_vault}}"; \
	export QDRANT_URL="$${QDRANT_URL:-http://localhost:$${QDRANT_PORT:-36333}}"; \
	export PYTHONPATH="$(BACKEND_DIR)/src"; \
	cd "$(BACKEND_DIR)" && UV_PROJECT_ENVIRONMENT="$(BACKEND_VENV)" uv run $(1)
endef

# ==========================================
# Docker コンテナ管理 (PostgreSQL, Qdrant, MCP)
# ==========================================
build:
	$(COMPOSE) down --remove-orphans
	$(COMPOSE) build

build-clean:
	$(COMPOSE) down --remove-orphans
	$(COMPOSE) build --no-cache

purge-data:
	@test "$(CONFIRM_DATA_DELETE)" = "YES" || (echo "Set CONFIRM_DATA_DELETE=YES to remove persistent volumes and host data dirs."; exit 1)
	$(COMPOSE) down --volumes --remove-orphans

logs:
	$(COMPOSE) logs -f --tail=200

# ==========================================
# 全体ライフサイクル (Containers + Host Backend)
# ==========================================
start:
	$(COMPOSE) up -d
	@$(MAKE) backend-start

stop:
	@$(MAKE) backend-stop
	$(COMPOSE) down

restart:
	$(COMPOSE) restart
	@$(MAKE) backend-restart

# ==========================================
# Backend アプリケーション管理 (Host venv)
# ==========================================
backend-install:
	@bash "$(SCRIPT_DIR)/install.sh"

backend-start:
	@bash "$(SCRIPT_DIR)/restart.sh"

backend-stop:
	@bash "$(SCRIPT_DIR)/stop.sh"

backend-restart:
	@bash "$(SCRIPT_DIR)/restart.sh"

backend-logs:
	@tail -f -n 200 "$(SCRIPT_DIR)/backend.log"

# ==========================================
# テスト・Alembic マイグレーション (Host venv -> PostgreSQL:35432)
# ==========================================
test:
	$(call RUN_BACKEND,pytest $(TEST_PATH) -v)

init-migration:
	$(call RUN_BACKEND,alembic revision --autogenerate -m "init")

revision:
	$(call RUN_BACKEND,alembic revision --autogenerate -m "$(MIGRATION_MSG)")

upgrade:
	$(call RUN_BACKEND,alembic upgrade head)

downgrade:
	$(call RUN_BACKEND,alembic downgrade -1)

alembic-current:
	$(call RUN_BACKEND,alembic current)

alembic-history:
	$(call RUN_BACKEND,alembic history --verbose)

# ==========================================
# MCP サーバー操作 (Container)
# ==========================================
mcp-shell:
	$(COMPOSE) exec mcp bash

mcp-test:
	$(COMPOSE) exec mcp uv run pytest tests -v

mcp-test-file:
	$(COMPOSE) exec mcp uv run pytest $(filter-out $@,$(MAKECMDGOALS)) -v

%:
	@:
