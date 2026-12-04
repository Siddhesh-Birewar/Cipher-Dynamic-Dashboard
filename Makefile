# CIPHER Foundation Portable Task Runner (macOS / Linux)
# Supports configurable ports without hardcoding private filesystem paths.

SHELL := /usr/bin/env bash
.ONESHELL:

POSTGRES_PORT ?= 5432
BACKEND_PORT ?= 8000
FRONTEND_PORT ?= 5173
CIPHER_DATABASE_URL ?= postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:$(POSTGRES_PORT)/cipher_dev
CIPHER_INTEGRATION_DATABASE_URL ?= $(CIPHER_DATABASE_URL)

UV_BIN ?= $(shell command -v uv || echo uv)
NPM_BIN ?= $(shell command -v npm || echo npm)

.PHONY: help setup db-up db-down migrate seed backend frontend test test-backend test-frontend types

help:
	@echo "CIPHER Foundation Development Targets:"
	@echo "  make setup         - Copy .env.example (if missing) and install backend + frontend deps"
	@echo "  make db-up         - Start PostgreSQL 16 (override port via POSTGRES_PORT=5433)"
	@echo "  make migrate       - Run Alembic upgrade head"
	@echo "  make seed          - Run idempotent fictional grievance dev seed"
	@echo "  make backend       - Start FastAPI dev server (BACKEND_PORT=$(BACKEND_PORT))"
	@echo "  make frontend      - Start Vite dev server (FRONTEND_PORT=$(FRONTEND_PORT))"
	@echo "  make test-backend  - Run ruff + pytest with PostgreSQL integration"
	@echo "  make test-frontend - Run typecheck, lint, format:check, vitest, and build"
	@echo "  make types         - Regenerate shared OpenAPI + TypeScript contracts"
	@echo "  make db-down       - Stop PostgreSQL without removing cipher_postgres_data"

setup:
	@[ -f .env ] || cp .env.example .env
	@cd backend && $(UV_BIN) sync --frozen --dev
	@cd frontend && $(NPM_BIN) ci

db-up:
	@POSTGRES_PORT=$(POSTGRES_PORT) docker compose up -d postgres --wait

db-down:
	@docker compose stop postgres

migrate:
	@cd backend && CIPHER_DATABASE_URL="$(CIPHER_DATABASE_URL)" $(UV_BIN) run alembic upgrade head

seed:
	@cd backend && CIPHER_DATABASE_URL="$(CIPHER_DATABASE_URL)" $(UV_BIN) run python -m app.db.seed

backend:
	@cd backend && CIPHER_DATABASE_URL="$(CIPHER_DATABASE_URL)" CIPHER_PORT="$(BACKEND_PORT)" \
		CIPHER_ALLOWED_ORIGINS="http://127.0.0.1:$(FRONTEND_PORT),http://localhost:$(FRONTEND_PORT)" \
		$(UV_BIN) run uvicorn app.main:app --host 127.0.0.1 --port "$(BACKEND_PORT)" --reload

frontend:
	@cd frontend && VITE_API_BASE_URL="http://127.0.0.1:$(BACKEND_PORT)" \
		$(NPM_BIN) run dev -- --host 127.0.0.1 --port "$(FRONTEND_PORT)"

test-backend:
	@cd backend && $(UV_BIN) run ruff check . && $(UV_BIN) run ruff format --check . && \
		CIPHER_INTEGRATION_DATABASE_URL="$(CIPHER_INTEGRATION_DATABASE_URL)" $(UV_BIN) run pytest

test-frontend:
	@cd frontend && $(NPM_BIN) run typecheck && $(NPM_BIN) run lint && \
		$(NPM_BIN) run format:check && $(NPM_BIN) run test && $(NPM_BIN) run build

test: test-backend test-frontend

types:
	@./scripts/generate_api_types.sh
