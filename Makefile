PYTHON ?= python3
IMAGE_REGISTRY ?= liki-local
IMAGE_TAG ?= local
GIT_COMMIT ?= $(shell git rev-parse HEAD)
GIT_SHA ?= $(shell git rev-parse --short=12 HEAD)
BUILD_TIME ?= $(shell date -u +%Y-%m-%dT%H:%M:%SZ)
SKILLS_DIR ?= $(abspath ../liki/skills)

.PHONY: help test test-counsel test-gateway test-unified test-release image-mcp image-expert run

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(firstword $(MAKEFILE_LIST)) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-24s %s\n", $$1, $$2}'

test: test-counsel test-gateway test-unified test-release ## Run all service tests

test-counsel: ## Run counsel MCP tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/counsel -q

test-gateway: ## Run product gateway MCP tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/product_gateway -q

test-unified: ## Run unified process composition tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/test_unified_service.py -q

test-release: ## Run release contract tests
	$(PYTHON) -m unittest discover -s scripts/release -p 'test_*.py'

image-mcp: ## Build the unified Liki MCP image
	docker build -f Dockerfile \
		--build-arg GIT_SHA=$(GIT_SHA) \
		--build-arg COMMIT=$(GIT_COMMIT) \
		--build-arg BUILD_TIME=$(BUILD_TIME) \
		-t $(IMAGE_REGISTRY)/liki-mcp:$(IMAGE_TAG) .

image-expert: ## Assemble the aggregate expert image from an agentgo base
	@test -n "$(BASE_IMAGE)" || { echo "BASE_IMAGE is required"; exit 2; }
	@build_root=$$(mktemp -d) && trap 'rm -rf "$$build_root"' EXIT && \
		mkdir -p "$$build_root"/deployment "$$build_root"/skills && \
		cp -r expert/deployment/* "$$build_root"/deployment/ && \
		cp -r "$(SKILLS_DIR)"/* "$$build_root"/skills/ && \
		docker build -f expert/Dockerfile \
		--build-arg BASE_IMAGE=$(BASE_IMAGE) \
		--build-arg COMMIT=$(GIT_COMMIT) \
		--build-arg BUILD_TIME=$(BUILD_TIME) \
		-t $(IMAGE_REGISTRY)/liki-expert:$(IMAGE_TAG) "$$build_root"

run: ## Run the unified Liki MCP locally
	PYTHONPATH=. $(PYTHON) -m uvicorn main:app --host 127.0.0.1 --port 8087
