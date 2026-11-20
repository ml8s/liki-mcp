<h1 align="center">
  <img src="assets/logo.svg" alt="Liki MCP logo" width="96" align="absmiddle">
  Liki MCP
</h1>

<p align="center">
  <strong>The production MCP runtime for Liki Astrology.</strong><br>
  Grounded charts · Sourced judgments · Chinese naming · Liu Yao · Qi Men
</p>

<p align="center">
  <a href="https://github.com/ml8s/liki-mcp/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/ml8s/liki-mcp/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://modelcontextprotocol.io"><img alt="MCP" src="https://img.shields.io/badge/MCP-compatible-0891B2?style=flat-square"></a>
  <a href="./LICENSE"><img alt="License" src="https://img.shields.io/github/license/ml8s/liki-mcp?style=flat-square"></a>
  <a href="https://liki.hk"><img alt="Website" src="https://img.shields.io/badge/site-liki.hk-22A374?style=flat-square"></a>
  <a href="./README.zh.md"><img alt="中文" src="https://img.shields.io/badge/docs-中文-4A9E6B?style=flat-square"></a>
</p>

> **Looking for the assistant-facing product?** Install and use
> [Liki Skill](https://github.com/ml8s/liki). This repository is the product
> service behind it. For interactive charts, visit [liki.hk](https://liki.hk).

## Overview

Liki MCP is one deployable product process. It combines deterministic Chinese
metaphysics calculations with Liki's judgment, naming, and divination surfaces,
then exposes them through a governed MCP contract. It does not generate charts
by prompt alone: calculation facts come from
[MingliGo](https://github.com/ml8s/mingligo), while counsel tools turn those
facts into structured, evidence-backed answers.

Like [Liki](https://github.com/ml8s/liki), this repository is a brand-facing
product surface. It is intentionally Liki-specific: it owns the Liki product
gateway, counsel semantics, expert assembly, paywall, and `hk.liki` MCP
identities. It is not a general-purpose library or agent runtime.

```mermaid
flowchart LR
    client["MCP client / product gateway"]

    subgraph liki["Liki MCP process"]
        product["/mcp product aggregate"]
        counsel["/counsel/mcp"]
    end

    engine["MingliGo fact service"]

    client -->|Streamable HTTP| product
    client -->|Streamable HTTP| counsel
    product -->|chart facts| engine
    counsel -->|chart facts| engine

    classDef client fill:#fff7ed,stroke:#ea580c,stroke-width:2px,color:#7c2d12
    classDef product fill:#eef2ff,stroke:#4f46e5,stroke-width:2px,color:#312e81
    classDef core fill:#ecfeff,stroke:#0891b2,stroke-width:2px,color:#164e63

    class client client
    class product,counsel product
    class engine core
    linkStyle default stroke:#94a3b8,stroke-width:2px
```

Liki MCP keeps product concerns separate from the calculation core.
[MingliGo](https://github.com/ml8s/mingligo) owns reproducible domain facts;
this repository owns product routing, tool exposure, counsel, and the `hk.liki`
release surface. [AgentGo](https://github.com/ml8s/agentgo) is used only to
validate that generated expert deployment against the general runtime contract.

## MCP surfaces

| Route | MCP identity | Purpose |
| --- | --- | --- |
| `/mcp` | `hk.liki/liki` | Product aggregate with tool allowlisting and optional paywall |
| `/counsel/mcp` | `hk.liki/counsel` | Judgment, naming, Liu Yao, and Qi Men answer surface |
| `/engine/mcp` | `hk.liki/engine` | Public chart-fact route proxied at the edge to MingliGo |

`/engine/mcp` is served by the independently deployable MingliGo MCP service.
The product process mounts `/mcp` and `/counsel/mcp`; deployment routing joins
all three public identities under one endpoint origin.

The aggregate exposes chart tools for BaZi, Zi Wei, Liu Yao, BaZhai, Xuan Kong,
Huangli, and cities, plus counsel tools for 用神, natal questions, annual
analysis, naming, Liu Yao, and Qi Men. Raw `qimen_chart` is intentionally not
exposed through the product aggregate; clients use the safer `qimen_ask`
surface instead.

## Why Liki MCP

| Concern | What Liki MCP provides |
| --- | --- |
| Deterministic charts | MingliGo facts with explicit time, location, and school inputs |
| Grounded judgment | Counsel outputs tied to structured factors and rules |
| Product boundary | Frozen tool exposure and protection against raw-chart leakage |
| Monetization | Optional AI A2M paywall with fail-closed payment authorization |
| Operations | Health/readiness probes, metrics, and digest-pinned deployment inputs |
| Expert assembly | Generated expert deployment validated by AgentGo |

## Quick start

Run the service locally:

```bash
make run
```

The service listens on `http://127.0.0.1:8087`. Point an MCP client at:

```text
http://127.0.0.1:8087/mcp
http://127.0.0.1:8087/counsel/mcp
```

Tool calls require a reachable MingliGo MCP upstream. By default it is expected
at `http://127.0.0.1:8081/mcp`; override it with `MINGLIGO_MCP_URL`. Check
readiness with:

```bash
curl http://127.0.0.1:8087/healthz
curl http://127.0.0.1:8087/readyz
```

## Deployment

The bundled compose file runs MingliGo MCP, Liki MCP, and an edge router.
Images are digest-pinned; do not replace them with mutable tags in production.

```bash
cp deploy/.env.example deploy/.env
# Replace both @sha256:000... values with immutable image digests.
docker compose --env-file deploy/.env -f deploy/compose.yaml up -d

curl http://127.0.0.1:8080/engine/mcp
curl http://127.0.0.1:8080/counsel/mcp
curl http://127.0.0.1:8080/mcp
```

## Development

```bash
make check      # compile sources and verify dependency parity
make test       # counsel, gateway, unified, expert, and release tests
make gate       # check + test
make image-mcp  # build the unified product-service image
```

Expert assembly is generated from `expert/deployment/liki-expert`, the Liki
Skill source, and the frozen tool catalog. Validate it with AgentGo:

```bash
make validate-expert
```

## Architecture

The detailed process and repository boundaries are in
[`ARCHITECTURE.md`](./ARCHITECTURE.md). In short:

- `mingligo` — pure, typed Chinese-metaphysics calculation library and fact MCP.
- `liki-mcp` — product aggregate, counsel, expert assembly, and release metadata.
- `liki` — installable Skill and user-facing product distribution.
- `liki-deploy` — deployment inputs, secrets, routing, and image resolution.

The public routes and identities are frozen:

```text
/engine/mcp  -> hk.liki/engine
/counsel/mcp -> hk.liki/counsel
/mcp         -> hk.liki/liki
```

## Contributing

Issues and pull requests are welcome. Keep the product/tool boundary explicit,
never move deterministic domain rules into gateway or prompt code, and run
`make gate` before submitting a change.

## License

Released under the [MIT License](./LICENSE).

> For Astrology, use [Liki](https://github.com/ml8s/liki).
