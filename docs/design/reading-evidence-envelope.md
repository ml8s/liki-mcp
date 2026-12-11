# Reading evidence envelope

## Scope

MCP reading tools expose a small evidence envelope.  It answers two questions:

1. which stable domain fact supports the reading;
2. what role that fact plays in this reading.

The envelope is **not** a canonical domain schema.  MingliGo remains the source
of truth for domain facts and provenance.  Canonical `basis_*` provenance stays
behind the MingliGo/API boundary unless a product tool explicitly decides to
publish it.

## Envelope

Every public reading evidence item uses:

```json
{
  "id": "stable-evidence-id",
  "source_kind": "chart",
  "source_ref": "chart.yong_shen",
  "layer": "primary",
  "fact": {}
}
```

| Field | Contract |
| --- | --- |
| `id` | Stable evidence ID within the reading. |
| `source_kind` | Global source category, not a type discriminator. |
| `source_ref` | Stable reference into the domain case or projection. |
| `layer` | Tool-local role in the reading. |
| `fact` | Self-contained domain payload. |

The global `source_kind` set is closed:

| Kind | Meaning |
| --- | --- |
| `chart` | A canonical chart fact. |
| `analysis` | A derived analysis fact. |
| `factor` | A selected factor group. |
| `assertion` | A named rule assertion. |

Adding a kind requires this document, contract tests, runtime tests, and real
benchmark coverage.

## Source references

Current references keep their domain-local, wire-stable grammar:

```text
chart.yong_shen.fu_shen
analysis.moving_relations.3
factors.stars
assertion:<assertion-id>
```

`source_ref` explains where a fact came from.  It must never select the JSON
Schema branch or a Python model.  Domain code may resolve a reference at
projection time, but the published envelope does not contain a reference-to-type
registry.

## Schema-size rule

`fact` stays a generic JSON value in the public MCP schema.  Domain code may
normalize and validate its shape; exhaustive public unions or registries that
correlate `source_ref` with a Python model are forbidden.

Standardization is not an absolute-zero-byte goal.  Standard-required fields may
be added, but they must be minimal and justified.  MCP remains a projected
product surface: canonical provenance and exhaustive domain fact trees stay out
unless a product decision explicitly exposes them.

Schema growth is controlled by the existing projection profile, publication
compaction, per-tool wire budgets, and the total published-schema budget.  A
budget increase is not a substitute for projection; if one is needed, it
requires a product reason and a before/after surface audit.
