# Open Issue Triage — 2026-12-31

## Baseline

- Live Counsel server: `d88e01d823f6`
- Live `/free/mcp`: initialize and `tools/list` pass
- Live tools: 20
- Verification method: current source + local MingliGo integration + live MCP calls

## Disposition

| Issue | Disposition | Remaining work |
| --- | --- | --- |
| #187 LiuYao chain | Confirmed P0; fixed in this branch | Live deploy + smoke |
| `natal_report_pack` runtime failure | New confirmed P0; fixed in this branch | Live deploy + smoke |
| #186 assertion / yongshen consistency | Confirmed; key normalization fixed | Remaining coverage and consistency audits |
| #184 calendar / shichen boundary | Confirmed; alias normalization fixed | Lunar/day-boundary and flow-year contract audits |
| #188 QiMen timing | Partially stale | Decide whether timing candidates need dates |
| #183 MCP availability | Mostly stale | Keep availability probe; investigate only new 502/TLS windows |
| #185 MCP transport | No current server repro | Close unless client/version repro is supplied |
| #182 AI Pay endpoint | Product decision required | Restore endpoint or close as retired |

## Fixed in this branch

### #187 LiuYao `qigua -> ask`

MingliGo publishes chart provenance as:

```json
{"subject": "...", "evidence": {...}}
```

Counsel previously required legacy `{id, evidence}`. The Counsel contract now
matches the canonical MingliGo subject shape.

Regression coverage:

- subject-shaped chart evidence validates;
- legacy id-shaped evidence fails closed;
- fixed-coin `liuyao_qigua -> liuyao_ask` integration passes with local MingliGo.

### `natal_report_pack`

The aggregate returned the canonical runtime chart, but its public output
contract expects the product projection. The pack now projects the chart before
publishing. The report schema also merges nested evidence definitions.

Regression coverage:

- report output passes its published schema;
- chart/natal digests agree;
- evidence index matches natal assertions;
- local benchmark includes a passing report-pack scenario.

### #186 Yongshen normalization

MingliGo REST aliases were not normalized before policy evaluation:

```text
zhu  -> primary
fu   -> secondary
zhu_yong -> primary_wuxing
fu_yong  -> secondary_wuxing
ge_ju_shen_shi_shen -> pattern_god_ten_god
中气 -> main_qi
```

The yongshen resolver now applies this projection boundary before policy
evaluation. The corrected summer-conflict subject now returns:

```text
status = needs_review
conflicts = [tiaohou_fuyi_conflict]
degradation = YONGSHEN_NOT_RESOLVED
```

The conflict is no longer silently hidden, and downstream naming tools reject
it as required.

### #186 Officer factor / `shi_109` fallback

`natal_chart` publishes ten-god states as `wang_shuai.shi_shen`, but the factor
evaluator read only `wang_shuai.shi_shen_states`. The evaluator therefore saw an
empty officer state and incorrectly hit the `shi_109` fallback.

The evaluator now accepts the canonical REST alias. Regression coverage asserts
that transparent/rooted officer states hit `官杀透` and `官杀得令或有根`.
On the golden subject, `natal_query` no longer returns `shi_109`.

### #184 Shichen alias

`subject_candidates` now normalizes documented Chinese aliases:

```text
午时 -> 午
子时 -> 子
早子时/晚子时 -> 子
```

This prevents schema-documented user input from failing at MingliGo.

## Remaining work

1. **#186 consistency audit**
   - officer/root evidence versus `shi_109` fallback;
   - parent-star contradictions;
   - `matched` / `filtered_by` attribution;
   - age-scoped rules;
   - naming unresolved fallback.

2. **#184 calendar boundary audit**
   - solar-to-lunar one-day drift;
   - late-Zi school selection;
   - Lichun versus lunar-year flow boundaries;
   - `natal_liupan` versus `natal_liunian_query` consistency.

3. **#188 timing semantics**
   Product decision required:
   - either add deterministic dates/date ranges to timing candidates;
   - or document that candidates are mechanism candidates, not dates.

4. **#183 availability**
   Add scheduled initialize/tools/list probes. Existing old-endpoint reports are
   stale; only new gateway failures require investigation.

5. **#185 transport compatibility**
   Close unless a client version and raw payload reproduce the failure.

6. **#182 AI Pay**
   Product decision required. Current main has retired the legacy endpoint.
