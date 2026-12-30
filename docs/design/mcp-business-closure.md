# Counsel MCP business closure

## Goal

The public MCP surface is a business surface, not a MingliGo passthrough. It
must expose the smallest set of closed transactions while keeping domain facts
and judgment layers explicit.

## Method families

| Family | Methods | Semantics |
| --- | --- | --- |
| Input helpers | `time_now`, `city_info`, `subject_candidates` | Normalize current time, place, and birth subject. `subject_candidates` is MingliGo-aligned by name and contract. |
| Natal facts | `natal_chart`, `natal_liupan`, `natal_bond` | Deterministic chart facts only; no assertions. |
| Natal judgment | `bazi_yongshen`, `natal_query`, `natal_liunian_query`, `natal_report_pack` | Deterministic useful-god, sourced assertion layers, and an aggregate report envelope. |
| Naming | `naming_surname`, `naming_pick`, `naming_character`, `naming_compose`, `naming_check` | Ordered naming workflow with user confirmation gates. |
| Divination | `liuyao_qigua`, `liuyao_ask`, `qimen_ask` | Event creation and bounded readings. |
| Calendar / Feng Shui | `huangli_ask`, `fengshui_ask` | Business-facing fact transactions. |

## Fact / assertion boundary

`natal_chart`, `natal_liupan`, and `natal_bond` return typed product projections
of canonical domain facts. They must not return `assertions`, rule IDs, classic
citations, or judgment counts. Internal derivation and provenance fields stay
server-side. Currently the natal assertion layers are only:

- `natal_query`: natal Bazi + Ziwei assertions.
- `natal_liunian_query`: annual assertions.
- `natal_report_pack`: an aggregate envelope over one chart, the unique useful-god
  decision, the same public natal/annual assertion projections, stable evidence
  indexes, and explicit degradation states. It performs no new semantic synthesis.

`natal_liupan` returns paired `periods`; each Bazi/Ziwei period retains its own
boundary facts. Flow month/day/hour and relationship compatibility must not
pretend to have a query layer until sourced rule tables exist. They return facts
and Skill must label the boundary.

## Unified inputs

- `Subject` is the canonical resolved birth subject from `subject_candidates`. Counsel proxies the same MingliGo method name; it does not expose a competing resolver.
- `CivilDateTime` is unresolved civil input. The backend owns standard-time
  resolution.
- `FlowWindow` / `DateWindow` are bounded civil windows.
- `EventContext` is the casting / charting time and place.
- Query longitude is separate from birth longitude.

## Internal dependencies

Counsel calls explicitly selected MingliGo methods; it must not discover
capabilities by catching 404 at runtime. MingliGo atomic methods are not exposed
as public MCP tools. Feng Shui, almanac, bond, base chart, and flow chart
methods are business transactions above those facts.

Canonical MingliGo output schemas are synced from MingliGo's generated
OpenAPI document. Product outputs may compose multiple canonical views behind a
closed envelope, but they must not replace a canonical view with
`dict[str, Any]` or silently accept undeclared fields.

The product boundary uses one deterministic, path-scoped projection per public
tool. It does not expose a `full` / `compact` switch: the projected schema is the
tool's formal output contract, while the canonical source schema remains an
internal validation gate. A missing required projection path is a contract error;
optional paths are explicit and reserved for documented branch variance.

The public tool surface has a repository test size budget. Semantics-preserving
`$defs` sharing is preferred over removing domain facts or widening schemas.
The budget is tightened as repeated canonical structures are shared; it is not
a reason to remove product-relevant domain facts.

## Current scope

`liuyao_qigua` supports `auto`, `coins`, and `yaos`. Existing-hexagram input by
name plus moving lines is not accepted until MingliGo owns that domain mapping.
Auto casting is non-idempotent and must not be retried.
