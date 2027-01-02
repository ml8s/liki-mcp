PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
PIP_INDEX_URL ?= https://pypi.tuna.tsinghua.edu.cn/simple
PIP_DEFAULT_TIMEOUT ?= 60
IMAGE_REGISTRY ?= liki-local
IMAGE_TAG ?= local
GIT_COMMIT ?= $(shell git rev-parse HEAD)
GIT_SHA ?= $(shell git rev-parse --short=12 HEAD)
BUILD_TIME ?= $(shell date -u +%Y-%m-%dT%H:%M:%SZ)
MCP_BENCHMARK_URL ?= http://127.0.0.1:18095/free/mcp
MCP_PROBE_URL ?= http://127.0.0.1:18095/free/mcp
BENCHMARK_OUTPUT ?= /tmp/liki-mcp-surface-benchmark.json
FIELD_AUDIT_JSON ?= /tmp/liki-surface-field-audit.json
FIELD_AUDIT_MARKDOWN ?= /tmp/liki-surface-field-audit.md

.PHONY: help ci check contract-sync contract-snapshot contract-snapshot-check benchmark-surface audit-surface test-contract-surface test-unit test-extra test test-counsel test-access test-boundaries gate test-local image-counsel run

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(firstword $(MAKEFILE_LIST)) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-24s %s\n", $$1, $$2}'

ci: check contract-snapshot-check test-contract-surface test-unit ## CI-only checks with no service startup or cross-repo integration

test-unit: test-access test-boundaries ## Run repository-local unit and contract tests

test-extra: test-counsel test-surface ## Run local checks that extend the CI subset

check: ## Static checks: compile sources and verify dependency parity
	$(PYTHON) -m compileall -q counsel/runtime counsel main.py scripts tests
	$(PYTHON) -m ruff check counsel tests scripts main.py
	$(PYTHON) scripts/check_dependency_parity.py

contract-sync: ## Sync canonical schemas from a local ../mingligo checkout
	$(MAKE) -C ../mingligo contract
	$(PYTHON) scripts/sync_mingligo_contracts.py

contract-snapshot: ## Regenerate Counsel tool contract snapshot for consumers
	PYTHONPATH=. $(PYTHON) scripts/generate_counsel_contract_snapshot.py

contract-snapshot-check: ## Fail when generated Counsel contracts drift
	PYTHONPATH=. $(PYTHON) scripts/generate_counsel_contract_snapshot.py --check

benchmark-surface: ## Benchmark token/context size and task-level facts against a running /free/mcp
	PYTHONPATH=. $(PYTHON) scripts/benchmark_mcp_surface.py --url $(MCP_BENCHMARK_URL) --output $(BENCHMARK_OUTPUT)

probe-surface: ## Probe a running /free/mcp for initialize, discovery, and required tools
	PYTHONPATH=. $(PYTHON) scripts/probe_mcp_surface.py --url $(MCP_PROBE_URL) \
		--require-tool natal_report_pack \
		--require-tool qimen_ask

audit-surface: ## Inventory public output fields against the latest benchmark report
	PYTHONPATH=. $(PYTHON) scripts/audit_surface_fields.py --benchmark $(BENCHMARK_OUTPUT) --json $(FIELD_AUDIT_JSON) --markdown $(FIELD_AUDIT_MARKDOWN)

test-contract-surface: ## Run CI-safe surface budget and benchmark coverage checks
	PYTHONPATH=. $(PYTHON) -m pytest tests/runtime/test_contract_surface_budget.py tests/counsel/test_surface_benchmark.py -q

test: test-unit test-extra ## Run all service tests

gate: ci test-extra ## Full source gate; always runs the CI subset first

test-local: ## Run full local MCP gate with a local MingliGo reference service
	./scripts/test-local.sh

test-counsel: ## Run counsel MCP tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/counsel -q

test-access: ## Run retained payment/access adapter tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/counsel_access -q

test-surface: ## Run free/pro surface composition tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/runtime -q

test-boundaries: ## Run repository and product-boundary tests
	PYTHONPATH=. $(PYTHON) -m pytest tests/test_repository_boundaries.py -q

image-counsel: ## Build the Counsel MCP runtime image
	docker build -f Dockerfile \
		--build-arg GIT_SHA=$(GIT_SHA) \
		--build-arg COMMIT=$(GIT_COMMIT) \
		--build-arg BUILD_TIME=$(BUILD_TIME) \
		--build-arg PIP_INDEX_URL=$(PIP_INDEX_URL) \
		--build-arg PIP_DEFAULT_TIMEOUT=$(PIP_DEFAULT_TIMEOUT) \
		-t $(IMAGE_REGISTRY)/counsel-mcp:$(IMAGE_TAG) .

run: ## Run Counsel MCP locally
	PYTHONPATH=. $(PYTHON) -m uvicorn main:app --host 127.0.0.1 --port 8087
