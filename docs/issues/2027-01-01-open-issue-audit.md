# Open issue audit — 2027-01-01

## Verified and ready to close

| Issue | Evidence |
| --- | --- |
| ml8s/liki #182 | `/api/aipay` is retired; no package, Skill, Web, or MCP catalog reference remains. Current product billing stays in Web credits and MCP is not double-charged. |
| ml8s/liki #183 | Production probe passes: initialize, discovery, and required tools on `https://liki.tokflux.com/free/mcp`; current Skill uses only that canonical endpoint. |
| ml8s/liki #184 | Shichen aliases, Lichun boundary facts, late-Zi facts, and solar/lunar ownership are covered by deterministic tests; no dated production repro remains. |
| ml8s/liki #185 | Live streamable-HTTP probe and MCP smoke pass; no client/version/raw-payload repro is attached. |
| ml8s/liki #186 | Yongshen alias normalization, officer/root states, parent-star truth tables, cross-topic attribution, and age-scoped projection are fixed with regressions. |
| ml8s/liki #187 | `liuyao_qigua -> liuyao_ask` passes locally and the 23-scenario live benchmark passes. |
| ml8s/liki #188 | QiMen timing preserves deterministic `dates`; local and live benchmarks pass. |
| ml8s/liki-mcp #1 | LiuYao publishes canonical `ben_gua` / `bian_gua`; Web consumes backend names and no longer derives hexagrams. |
| ml8s/liki-mcp #7 | Reviewed product decision: canonical 24-mountain indices stay in the backend, while mapping an index to an existing Luoshu card is UI projection. |

## Intentionally open

| Issue | Current status |
| --- | --- |
| ml8s/liki-mcp #3 | LiuYao lines still lack explicit backend polarity. |
| ml8s/liki-mcp #4 | Annual/date Ziwei stars still lack structural categories. |
| ml8s/liki-mcp #5 | Web still owns several StandardTime constructions; backend resolution is not complete. |
| ml8s/liki-mcp #6 | Web still constructs a Bazhai subject timestamp from birth year; direct birth-year/gender contract is not implemented. |

## Verification snapshot

- Production MCP: `acb4f5dd132e`, 20 tools, required-tool probe passes.
- Live surface benchmark: 23 / 23 scenarios pass.
- Production smoke: US standard and MCP pass; CN MCP passes.
- liki CI on `334571b565d`: passing.
- liki-mcp and mingligo CI: passing.
