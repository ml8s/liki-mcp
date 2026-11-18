# Liki MCP architecture

Liki MCP is one deployable product process. It exposes:

| Route | MCP identity | Purpose |
|---|---|---|
| `/counsel/mcp` | `hk.liki/counsel` | Judgment, assertions, naming, and divination answers |
| `/mcp` | `hk.liki/liki` | Product aggregate with tool allowlist and paywall |

The process mounts both surfaces in one Starlette application and runs their
MCP session-manager lifespan. Deterministic charts are not duplicated here:
it consumes `mingligo-mcp` over Streamable HTTP MCP.

Repository boundaries:

- `mingligo` owns pure Go fact computation. Its MCP is an example, not product.
- `liki-mcp` owns counsel, the product gateway, expert assembly, and `hk.liki`
  release metadata.
- `liki` owns only the installable Skill distribution.
- `liki-deploy` owns deployment inputs, secrets, routing, and immutable image
  resolution.

The three public MCP routes and identities are frozen: `/engine/mcp ->
hk.liki/engine`, `/counsel/mcp -> hk.liki/counsel`, and `/mcp ->
hk.liki/liki`.
