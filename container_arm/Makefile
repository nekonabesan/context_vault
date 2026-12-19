.PHONY: \
	build build-clean start stop restart logs \
	backend-install backend-start backend-stop backend-restart backend-logs \
	mcp-install mcp-start mcp-stop mcp-restart mcp-logs mcp-test mcp-test-file \
	test migrate revision upgrade downgrade \
	alembic-current alembic-history init-migration purge-data

MIGRATION_MSG ?= auto_migration
TEST_PATH ?= tests/

# パス定義（Makefile は container_arm/ に配置される前提）
PROJECT_ROOT := $(abspath ..)
BACKEND_DIR := $(PROJECT_ROOT)/backend
BACKEND_VENV := $(BACKEND_DIR)/.venv
BACKEND_SCRIPT_DIR := $(abspath script/backend)
BACKEND_LOG_FILE := $(PROJECT_ROOT)/logs/backend.log

MCP_DIR := $(PROJECT_ROOT)/mcp
MCP_VENV := $(MCP_DIR)/.venv
MCP_SCRIPT_DIR := $(abspath script/mcp)
MCP_LOG_FILE := $(MCP_DIR)/logs/mcp.log

# Context Vault 専用 Compose Project
COMPOSE := $(shell (docker compose version >/dev/null 2>&1 && echo "docker compose -p context_vault_arm") || (docker-compose --version >/dev/null 2>&1 && echo "docker-compose -p context_vault_arm") || echo "docker-compose -p context_vault_arm")

# ホスト側 Backend コマンド実行用ラッパー（backend/.venv の実行ファイルを直接呼び出し）
define RUN_BACKEND
	@cd "$(BACKEND_DIR)" && "$(BACKEND_VENV)/bin/$(firstword $(1))" $(wordlist 2,$(words $(1)),$(1))
endef

# ホスト側 MCP コマンド実行用ラッパー（mcp/.venv の実行ファイルを直接呼び出し）
define RUN_MCP
	@cd "$(MCP_DIR)" && "$(MCP_VENV)/bin/$(firstword $(1))" $(wordlist 2,$(words $(1)),$(1))
endef

# ==========================================
# Docker コンテナ管理 (PostgreSQL, Qdrant)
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
# 全体ライフサイクル (Containers + Host Backend + Host MCP)
# ==========================================
start:
	$(COMPOSE) up -d
	@$(MAKE) backend-start
	@$(MAKE) mcp-start

stop:
	@$(MAKE) mcp-stop
	@$(MAKE) backend-stop
	$(COMPOSE) down

restart:
	$(COMPOSE) restart
	@$(MAKE) backend-restart
	@$(MAKE) mcp-restart

# ==========================================
# Backend アプリケーション管理 (Host venv)
# ==========================================
backend-install:
	@bash "$(BACKEND_SCRIPT_DIR)/install.sh"

backend-start:
	@bash "$(BACKEND_SCRIPT_DIR)/restart.sh"

backend-stop:
	@bash "$(BACKEND_SCRIPT_DIR)/stop.sh"

backend-restart:
	@bash "$(BACKEND_SCRIPT_DIR)/restart.sh"

backend-logs:
	@mkdir -p "$(dir $(BACKEND_LOG_FILE))" && touch "$(BACKEND_LOG_FILE)"
	@tail -f -n 200 "$(BACKEND_LOG_FILE)"

# ==========================================
# MCP アプリケーション管理 (Host venv)
# ==========================================
mcp-install:
	@bash "$(MCP_SCRIPT_DIR)/install.sh"

mcp-start:
	@bash "$(MCP_SCRIPT_DIR)/start.sh"

mcp-stop:
	@bash "$(MCP_SCRIPT_DIR)/stop.sh"

mcp-restart:
	@bash "$(MCP_SCRIPT_DIR)/restart.sh"

mcp-logs:
	@mkdir -p "$(dir $(MCP_LOG_FILE))" && touch "$(MCP_LOG_FILE)"
	@tail -f -n 200 "$(MCP_LOG_FILE)"

mcp-test:
	$(call RUN_MCP,pytest $(TEST_PATH) -v)

mcp-test-file:
	$(call RUN_MCP,pytest $(filter-out $@,$(MAKECMDGOALS)) -v)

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

%:
	@:
