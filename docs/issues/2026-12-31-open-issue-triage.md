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
| #186 assertion / yongshen consistency | Fixed: normalization, parent-star truth tables, attribution, and age scope | Live deploy + smoke |
| #184 calendar / shichen boundary | Audited; alias and boundary facts covered by deterministic regressions | Close unless a dated live repro appears |
| #188 QiMen timing | Fixed: deterministic dates published | Deploy + verify `dates` in live smoke |
| #183 MCP availability | Mostly stale | Use `make probe-surface`; investigate only new 502/TLS windows |
| #185 MCP transport | No current server repro | Probe is regression coverage; close unless client/version repro is supplied |
| #182 AI Pay endpoint | Stale: endpoint retired in current main | Close as retired and remove stale client/docs references |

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

### #188 QiMen timing dates

MingliGo already returns deterministic trigger dates, but Counsel dropped the
`dates` array during projection. Qimen timing candidates now preserve:

```json
{
  "dates": [
    {
      "trigger_date": "...",
      "zhi": "...",
      "match": "..."
    }
  ]
}
```

No model-side date guessing is allowed. Regression coverage requires every
timing date to expose `trigger_date`, `zhi`, and `match`.

### #186 Parent-star truth tables

`偏财弱` and `印星弱` previously expressed “present but untimely” as OR
branches, so a rooted/timely-miss star could be both strong and weak. Both
factors now require one closed condition group:

```text
present = 1 AND timely = 0 AND rooted = 0
```

The duplicate parent-relation positive row `liu_306` was removed; `liu_302`
is the only normal parent-relation assertion. Regression coverage now checks
the father-state truth table and duplicate-free parent-relation output.

### #186 Cross-cutting assertion attribution

`应期` and `大限` rows previously inherited every selected topic merely because
their source domain was cross-cutting. This caused career conclusions to be
published under health and other unrelated topics.

`topic_routes.json` now contains a closed `assertion_topics` map for every
cross-cutting assertion ID. Topic routing applies this assertion-level map
before domain fallback, and `filtered_by` remains the single attribution
ledger. A regression enforces full coverage, valid topics, and no duplicate
topic assignment.

### #186 Age-scoped report surface

Assertion outputs now publish an explicit `age_scope` with `as_of_date`,
`age_years`, `minor`, and `withheld_topics`. Calendar age is computed from the
subject standard time, not estimated by the model.

For a subject under 18, the adult topics `marriage`, `children`, `career`, and
`wealth` are projected out. A wholly filtered hit is counted under
`filtered_by.age_scope`; a cross-cutting hit only loses its adult topic and can
still support an applicable topic. Report packs emit `AGE_SCOPE_FILTERED` for
each withheld topic instead of misleading `TOPIC_NO_ASSERTIONS`.

The Liki Skill consumes the same boundary: minor reports emphasize personality,
study, health, family, social, origin, mental, adversity, and relocation, and
do not produce adult career/wealth/marriage/children strategy.

### #186 Naming unresolved fallback

The product decision is fail-closed. `naming_pick` does not invent a fallback
pool, and `naming_check` rejects `needs_review` / `unresolved` yongshen for
five-element role judgment. Existing regression coverage remains the guard.

### #184 Calendar boundary audit

No one-day drift was reproduced in current main. The boundary ownership is:

- Bazi year/month uses solar terms and publishes `nian_jie` / `jie_qi` facts;
- Ziwei flow year uses lunar new year and publishes lunar boundary facts;
- 23:00–24:00 is late Zi and the flow-hour view carries the shichen boundary;
- solar-to-lunar conversion uses the selected local/official reference and is
  covered by golden and round-trip calendar tests.

A new Bazi regression locks the Lichun boundary day and `lichun_year` fact in
the public flow-year view. `natal_liupan` and `natal_liunian_query` reuse the
same domain-owned MingliGo flow services rather than recomputing dates in
Counsel or the Skill.

## Remaining work

1. **Deploy and live smoke**
   Deploy current `liki-mcp` and verify `natal_report_pack`, LiuYao chain,
   shichen aliases, QiMen dates, and minor `AGE_SCOPE_FILTERED` on live data.

2. **#183 availability**
   Use `make probe-surface` for scheduled initialize/tools/list probes. Existing
   old-endpoint reports are stale; only new gateway failures require
   investigation.

3. **#185 transport compatibility**
   The standardized availability probe covers initialize, discovery, and the
   required-tool contract on streamable HTTP. Close old reports unless a client
   version and raw payload reproduce the failure.

4. **#182 AI Pay**
   Resolved as retired. Current main intentionally removed the legacy endpoint;
   close stale reports and remove stale references.

5. **Issue housekeeping**
   GitHub CLI auth is invalid. After re-auth, comment/close #182/#183/#185 and
   attach this triage to #184/#186/#187/#188.
