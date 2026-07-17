.PHONY: help install dev lint format deploy-agentcore

help:  ## Show this help
	@awk 'BEGIN {FS = ":.*##"; printf "Targets:\n"} /^[a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

install:  ## Install dependencies
	uv sync

dev:  ## Run the approval API
	uv run uvicorn app.main:app --reload --port 8000

lint:  ## Lint Python
	uv run ruff check .

format:  ## Format Python
	uv run ruff format .

deploy-agentcore:  ## Deploy to Bedrock AgentCore
	./scripts/deploy_agentcore.sh
