# Liki MCP product architecture

## Repository versus product

`liki-mcp` is a product repository. It is not a deployed runtime and must not
appear as a service, image, route, or environment prefix.

Current product:

```text
liki-mcp repository
  └── counsel-mcp product
        ├── /free/mcp
        └── /pro/mcp
```

Future product runtimes may be added to this repository, but each must have an
explicit domain product name.

## Runtime

`counsel-mcp` is one implementation exposed through two policy surfaces:

| Surface | Policy | Transport |
| --- | --- | --- |
| `/free/mcp` | `FREE_POLICY` | public |
| `/pro/mcp` | `PRO_POLICY` | Bearer key |

Both surfaces share tool implementations. Policies own tool visibility and
access mode; they do not duplicate behavior.

## Dependencies

```text
counsel-mcp
  → mingligo-api /mingligo/api/*
```

MingliGo owns deterministic Chinese-metaphysics facts and canonical Views.
It also owns the generated OpenAPI 3.1 / JSON Schema 2020-12 contract for those
Views. Counsel syncs that generated contract as a reviewed snapshot, validates
canonical facts against it, and publishes typed, path-scoped product projections
derived from the same schemas. Counsel owns judgment composition, naming policy,
divination answers, and MCP product envelopes. Domain rules do not move into
prompts or deployment code.

## Repository boundaries

- `mingligo` — pure domain computation and domain API.
- `liki-mcp` — repository hosting Liki MCP products; current product is
  `counsel-mcp`.
- `liki` — installable Skill, user-facing distribution, and Liki expert
  assembly. Counsel publishes capability contracts; it never assembles prompts,
  skills, or AgentDeployment artifacts.
- `liki-deploy` — deployment inputs, secrets, routing, and immutable image
  resolution.

## Public contract

```text
/free/mcp       -> counsel free tools
/pro/mcp        -> counsel protected tools
/mingligo/api/* -> deterministic domain facts
```

The retired aggregate routes are `/mcp`, `/counsel/mcp`, and `/engine/mcp`.
They must not return.

## Contract source chain

```text
MingliGo Go domain Views
  → generated OpenAPI 3.1 + JSON Schema 2020-12
  → tools/mingligo-contract-snapshot.json
  → canonical source validation
  → path-scoped deterministic product projection
  → public outputSchema + runtime validation
  → MCP tools/list / tools/call
```

The snapshot records the MingliGo source commit and OpenAPI digest. It is
updated only by `scripts/sync_mingligo_contracts.py`; canonical fact schemas
are never hand-edited in `liki-mcp`. Product inputs and product envelopes remain
typed Pydantic contracts owned by Counsel.

Repeated flow-chart field schemas are shared through local JSON Schema
`$defs`. Sharing is publication compaction only: it never changes a field,
required set, enum, or runtime value.
Repeated Bazi pillars and Ziwei bond palaces use the same mechanism.
Context-cost and task-fact baselines are measured by the contract surface
benchmark documented in `docs/design/contract-surface-benchmark.md`.
