PYTHON ?= python3
PIP_INDEX_URL ?= https://pypi.tuna.tsinghua.edu.cn/simple
PIP_DEFAULT_TIMEOUT ?= 60
IMAGE_REGISTRY ?= liki-local
IMAGE_TAG ?= local
GIT_COMMIT ?= $(shell git rev-parse HEAD)
GIT_SHA ?= $(shell git rev-parse --short=12 HEAD)
BUILD_TIME ?= $(shell date -u +%Y-%m-%dT%H:%M:%SZ)
SKILLS_DIR ?= $(abspath ../liki/skills)
AGENTGO_DIR ?= $(abspath ../agentgo)
GO ?= go

.PHONY: help ci check test-unit test-extra test test-counsel test-gateway test-unified test-boundaries test-expert test-release gate test-local image-mcp image-expert validate-expert run

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(firstword $(MAKEFILE_LIST)) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-24s %s\n", $$1, $$2}'

ci: check test-unit ## CI-only checks with no service startup or cross-repo integration

test-unit: test-gateway test-boundaries test-release ## Run repository-local unit and contract tests

test-extra: test-counsel test-unified test-expert ## Run local checks that extend the CI subset

check: ## Static checks: compile sources and verify dependency parity
	$(PYTHON) -m compileall -q counsel gateway main.py scripts tests
	$(PYTHON) scripts/check_dependency_parity.py

test: test-unit test-extra ## Run all service tests

gate: ci test-extra ## Full source gate; always runs the CI subset first

test-local: ## Run full local MCP gate with a local MingliGo reference service
	./scripts/test-local.sh

test-counsel: ## Run counsel MCP tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/counsel -q

test-gateway: ## Run product gateway MCP tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/product_gateway -q

test-unified: ## Run unified process composition tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/test_unified_service.py -q

test-boundaries: ## Run repository and product-boundary tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/test_repository_boundaries.py -q

test-expert: ## Run expert deployment generator tests
	$(PYTHON) -m unittest discover -s scripts/expert -p 'test_*.py'

test-release: ## Run release manifest tests
	$(PYTHON) -m unittest discover -s scripts/release -p 'test_*.py'

image-mcp: ## Build the unified Liki MCP image
	docker build -f Dockerfile \
		--build-arg GIT_SHA=$(GIT_SHA) \
		--build-arg COMMIT=$(GIT_COMMIT) \
		--build-arg BUILD_TIME=$(BUILD_TIME) \
		--build-arg PIP_INDEX_URL=$(PIP_INDEX_URL) \
		--build-arg PIP_DEFAULT_TIMEOUT=$(PIP_DEFAULT_TIMEOUT) \
		-t $(IMAGE_REGISTRY)/liki-mcp:$(IMAGE_TAG) .

$(SKILLS_DIR)/liki/SKILL.md:
	@test -f "$@" || { echo "Liki skill source is required: $@" >&2; exit 2; }

image-expert: ## Generate and assemble the aggregate expert image
	@test -n "$(BASE_IMAGE)" || { echo "BASE_IMAGE is required"; exit 2; }
	@build_root=$$(mktemp -d) && trap 'rm -rf "$$build_root"' EXIT && \
		mkdir -p "$$build_root"/deployment "$$build_root"/skills && \
		$(PYTHON) scripts/expert/generate_deployment.py \
			--config expert/deployment/liki-expert \
			--skill-file "$(SKILLS_DIR)/liki/SKILL.md" \
			--tool-catalog tools/mcp-tool-catalog.json \
			--output "$$build_root"/deployment \
			--git-sha "$(GIT_SHA)" && \
		cp -r "$(SKILLS_DIR)"/* "$$build_root"/skills/ && \
		docker build -f expert/Dockerfile \
		--build-arg BASE_IMAGE=$(BASE_IMAGE) \
		--build-arg COMMIT=$(GIT_COMMIT) \
		--build-arg BUILD_TIME=$(BUILD_TIME) \
		-t $(IMAGE_REGISTRY)/liki-expert:$(IMAGE_TAG) "$$build_root"

validate-expert: ## Generate and validate the expert deployment with agentgo
	@build_root=$$(mktemp -d) && trap 'rm -rf "$$build_root"' EXIT && \
		$(PYTHON) scripts/expert/generate_deployment.py \
			--config expert/deployment/liki-expert \
			--skill-file "$(SKILLS_DIR)/liki/SKILL.md" \
			--tool-catalog tools/mcp-tool-catalog.json \
			--output "$$build_root" \
			--git-sha "$(GIT_SHA)" && \
		cd "$(AGENTGO_DIR)" && $(GO) run ./cmd/agentgo validate -deployment "$$build_root/deployment.json"

run: ## Run the unified Liki MCP locally
	PYTHONPATH=. $(PYTHON) -m uvicorn main:app --host 127.0.0.1 --port 8087
