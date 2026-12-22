.PHONY: setup test up down shell lint fmt run-local help

# ---------------------------------------------------------------------------
# AntBox FDE — Makefile
# ---------------------------------------------------------------------------

help:  ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Local development (no Docker)
# ---------------------------------------------------------------------------

run-local:  ## One-click setup + run on Windows (no Docker)
	scripts/run-local.bat

setup-local:  ## Initialize DB and load events (local PostgreSQL)
	python scripts/setup_db.py
	python scripts/load_events.py

# ---------------------------------------------------------------------------
# Docker Compose
# ---------------------------------------------------------------------------

up:  ## Bring up Postgres + the service (Docker Compose)
	docker-compose up -d

down:  ## Stop Docker services
	docker-compose down

setup: up  ## Full Docker setup: wait for Postgres, load data, replay pack
	@echo "Waiting for Postgres to be ready..."
	@until docker-compose exec -T postgres pg_isready -U antbox -d antbox; do sleep 2; done
	@echo "Loading static reference data..."
	docker-compose exec -T app python scripts/load_static.py
	@echo "Replaying the full event pack through /webhooks/events..."
	docker-compose exec -T app python scripts/replay_pack.py

# ---------------------------------------------------------------------------
# Testing
# ---------------------------------------------------------------------------

test:  ## Run the pytest suite (20 tests)
	docker-compose exec -T app pytest -q

test-local:  ## Run tests locally (requires PostgreSQL running)
	pytest -q

# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

shell:  ## Open a shell inside the app container
	docker-compose exec app sh

lint:  ## Run flake8 linter (Docker)
	docker-compose exec -T app python -m flake8 app scripts tests || true

fmt:  ## Run black formatter (Docker)
	docker-compose exec -T app python -m black app scripts tests || true
