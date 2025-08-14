.PHONY: help install dev-install test lint format type-check clean docker-up docker-down

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-15s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install production dependencies
	pip install -r requirements.txt

dev-install: ## Install development dependencies
	pip install -r requirements-dev.txt
	pre-commit install

test: ## Run tests
	pytest

test-cov: ## Run tests with coverage
	pytest --cov=apps --cov=core --cov=kiro --cov-report=html --cov-report=term

lint: ## Run linting
	ruff check .

format: ## Format code
	ruff format .

type-check: ## Run type checking
	mypy .

clean: ## Clean up generated files
	find . -type d -name __pycache__ -delete
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache
	rm -rf .mypy_cache
	rm -rf .coverage
	rm -rf htmlcov
	rm -rf dist
	rm -rf build
	rm -rf *.egg-info

docker-up: ## Start development infrastructure
	docker compose -f infra/docker/compose.yaml up -d

docker-down: ## Stop development infrastructure
	docker compose -f infra/docker/compose.yaml down

docker-logs: ## Show infrastructure logs
	docker compose -f infra/docker/compose.yaml logs -f

api: ## Run API server
	uvicorn apps.api.main:app --reload --port 8000

worker: ## Run Temporal worker
	python -m apps.worker.main

ui: ## Run Streamlit UI
	streamlit run apps/ui/main.py

all-services: ## Run all services (requires multiple terminals)
	@echo "Run these commands in separate terminals:"
	@echo "make api"
	@echo "make worker"
	@echo "make ui"