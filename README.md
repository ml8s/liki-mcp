<h1 align="center">
  Liki MCP products
</h1>

<p align="center">
  <strong>Product runtimes maintained in the <code>liki-mcp</code> repository.</strong><br>
  Current product: <code>counsel-mcp</code>
</p>

<p align="center">
  <a href="https://github.com/ml8s/liki-mcp/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/ml8s/liki-mcp/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://modelcontextprotocol.io"><img alt="MCP" src="https://img.shields.io/badge/MCP-compatible-0891B2?style=flat-square"></a>
  <a href="./LICENSE"><img alt="License" src="https://img.shields.io/github/license/ml8s/liki-mcp?style=flat-square"></a>
  <a href="https://liki.hk"><img alt="Website" src="https://img.shields.io/badge/site-liki.hk-22A374?style=flat-square"></a>
  <a href="./README.zh.md"><img alt="中文" src="https://img.shields.io/badge/docs-中文-4A9E6B?style=flat-square"></a>
</p>

## Naming contract

`liki-mcp` is the repository name, not a deployed product. It can host one or
more Liki product runtimes over time.

| Layer | Name | Meaning |
| --- | --- | --- |
| Repository | `liki-mcp` | Source repository and ownership boundary |
| Current product | `counsel-mcp` | The only deployed MCP product today |
| Free surface | `/free/mcp` | Public Counsel tools |
| Protected surface | `/pro/mcp` | Bearer-key guarded Counsel tools |
| Fact API | `/mingligo/api/*` | MingliGo deterministic domain API |

Do not introduce a runtime service, image, environment prefix, or public route
called `liki-mcp`.

## Overview

`counsel-mcp` exposes chart facts, sourced judgments, naming, divination,
almanac and Feng Shui facts through a governed MCP contract. It never invents charts from prompts: deterministic
facts come from the MingliGo domain API, and Counsel turns those facts into
structured, evidence-backed answers.

```mermaid
flowchart LR
    client["Web / Agent / MCP client"]

    subgraph counsel["counsel-mcp"]
        free["/free/mcp"]
        pro["/pro/mcp"]
    end

    api["mingligo-api<br>/mingligo/api"]

    client --> free
    client --> pro
    free --> api
    pro --> api
```

## MCP surfaces

| Route | Access | Purpose |
| --- | --- | --- |
| `/free/mcp` | Public | Counsel product tools |
| `/pro/mcp` | Bearer key | Same tool implementation behind a protected policy surface |

`COUNSEL_MCP_PRO_API_KEY` is fail-closed. If it is absent, `/pro/mcp` returns
`503 pro_surface_not_configured`; if the bearer key is wrong, it returns
`401 pro_surface_unauthorized`.

## Quick start

```bash
make run
```

With a local MingliGo API:

```bash
MINGLIGO_API_URL=http://127.0.0.1:18082/mingligo/api make run
```

Check:

```bash
curl http://127.0.0.1:8087/livez
curl http://127.0.0.1:8087/readyz
```

The MCP endpoints are:

```text
http://127.0.0.1:8087/free/mcp
http://127.0.0.1:8087/pro/mcp
```

## Build

```bash
make check          # compile and dependency-parity checks
make test           # source gate plus extended local tests
make image-counsel  # build the counsel-mcp image
```

## Architecture

- `mingligo` — pure domain computation and `/mingligo/api/*`.
- `liki-mcp` — repository that hosts Liki product runtimes.
- `counsel-mcp` — current product in this repository.
- `liki` — installable Skill, user-facing distribution, and expert assembly.
- `liki-deploy` — routing, secrets, immutable images, and deployment.

See [`ARCHITECTURE.md`](./ARCHITECTURE.md).

## Contributing

Keep domain rules in MingliGo, capability contracts in Counsel, expert assembly
in liki, and deployment policy in liki-deploy. Run `make gate` before submitting
a change.

## License

Released under the [MIT License](./LICENSE).

> For Astrology, use [Liki](https://github.com/ml8s/liki).
