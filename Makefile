PYTHON ?= python3
IMAGE_REGISTRY ?= liki-local
IMAGE_TAG ?= local
GIT_COMMIT ?= $(shell git rev-parse HEAD)
GIT_SHA ?= $(shell git rev-parse --short=12 HEAD)
BUILD_TIME ?= $(shell date -u +%Y-%m-%dT%H:%M:%SZ)

.PHONY: help test test-counsel test-gateway image-counsel image-gateway run-gateway

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(firstword $(MAKEFILE_LIST)) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-24s %s\n", $$1, $$2}'

test: test-counsel test-gateway ## Run all service tests

test-counsel: ## Run counsel MCP tests
	cd services/counsel-mcp && $(PYTHON) -m pytest tests -q

test-gateway: ## Run product gateway MCP tests
	cd services/gateway && $(PYTHON) -m pytest tests -q

image-counsel: ## Build counsel MCP image
	docker build -f services/counsel-mcp/Dockerfile \
		--build-arg GIT_SHA=$(GIT_SHA) \
		--build-arg COMMIT=$(GIT_COMMIT) \
		--build-arg BUILD_TIME=$(BUILD_TIME) \
		-t $(IMAGE_REGISTRY)/liki-counsel:$(IMAGE_TAG) services/counsel-mcp

image-gateway: ## Build the Liki product MCP image
	docker build -f services/gateway/Dockerfile \
		--build-arg GIT_SHA=$(GIT_SHA) \
		--build-arg COMMIT=$(GIT_COMMIT) \
		--build-arg BUILD_TIME=$(BUILD_TIME) \
		-t $(IMAGE_REGISTRY)/liki-mcp:$(IMAGE_TAG) services/gateway

run-gateway: ## Run the Liki product MCP gateway locally
	cd services/gateway && $(PYTHON) -m app.main
