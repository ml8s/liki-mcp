# Liki MCP

This repository contains the deployable Liki MCP product service:

- `/mcp`: the `hk.liki/liki` product aggregate.
- `/counsel/mcp`: the `hk.liki/counsel` judgment surface.

It consumes the independently built `mingligo-mcp` fact service over MCP.
The product identity is supplied by deployment and is never owned by
MingliGo.

## Local checks

```bash
make test
```

## Local deployment

Set `MINGLIGO_MCP_IMAGE` and `LIKI_MCP_IMAGE` to digest-pinned OCI images:

```bash
cp deploy/.env.example deploy/.env
# Replace both @sha256:000... values with immutable image digests.
docker compose --env-file deploy/.env -f deploy/compose.yaml up -d
curl http://127.0.0.1:8080/engine/mcp
curl http://127.0.0.1:8080/counsel/mcp
curl http://127.0.0.1:8080/mcp
```
