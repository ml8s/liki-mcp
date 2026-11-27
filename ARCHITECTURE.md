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
Counsel owns judgment composition, naming policy, divination answers, and MCP
tool contracts. Domain rules do not move into prompts or deployment code.

## Repository boundaries

- `mingligo` — pure domain computation and domain API.
- `liki-mcp` — repository hosting Liki MCP products; current product is
  `counsel-mcp`.
- `liki` — installable Skill and user-facing product distribution.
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
