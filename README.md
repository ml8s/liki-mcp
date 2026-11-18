# Liki MCP

This repository contains the deployable MCP services for Liki:

- `services/gateway`: the Liki product aggregate MCP.
- `services/counsel-mcp`: the judgment/counsel MCP.

The deterministic fact engine is independently built from `mingligo`.

## Local checks

```bash
make test-counsel
make test-gateway
```

## Local deployment

Set `MINGLIGO_MCP_IMAGE` to the pinned MingliGo MCP image, then:

```bash
docker compose -f deploy/compose.yaml up -d
```
