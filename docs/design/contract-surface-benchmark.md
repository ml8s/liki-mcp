# Contract surface benchmark

The MCP surface benchmark verifies both context cost and task-level facts. It
uses the official Python MCP client against a running `/free/mcp` endpoint; it
does not synthesize results or ask an LLM whether an answer "looks good".

## Run

```bash
# Start the normal Counsel MCP process first.
make benchmark-surface
```

Defaults:

```text
MCP_BENCHMARK_URL=http://127.0.0.1:18095/free/mcp
BENCHMARK_OUTPUT=/tmp/liki-mcp-surface-benchmark.json
```

## Covered task families

The benchmark covers representative product tasks rather than merely calling
every tool once:

- birth-time calibration
- Bazi useful-god resolution
- natal career reading
- annual career reading
- complete chart facts
- daily flow facts
- compatibility facts
- surname discovery, character picking, composition, and name checking
- LiuYao casting and reading
- QiMen timing decision
- HuangLi date suitability
- Bazhai and XuanKong facts

## Checks

For every call, the benchmark validates:

- arguments against the published `inputSchema`
- `structuredContent` against the published `outputSchema`
- `TextContent` presence
- `TextContent` JSON equals `structuredContent`
- task-specific domain facts are present and internally consistent

For example, natal career calls require both Bazi and Ziwei assertion arrays to
have stable assertion IDs, matching return counts, and only the requested life
topic.

## Metrics

The report records wire bytes, Unicode characters, and a deterministic token
estimate for:

- `tools/list`
- task arguments
- input schemas
- output schemas
- `structuredContent`
- `TextContent`

The estimator is intentionally vendor-independent: CJK characters are counted
near one token each; other text is estimated at roughly four characters per
token. Treat the number as a regression baseline, not an OpenAI tokenizer
result.

## Gate

`tests/counsel/test_surface_benchmark.py` locks scenario coverage and quality
callback coverage. `tests/counsel/test_mingligo_contracts.py` enforces the
public `tools/list` size budget.
The CI-safe size budget and benchmark coverage checks run through
`make ci`; the full HTTP benchmark remains a local or deployed-environment gate.

## Field necessity matrix

After generating a benchmark report with results, inventory every public field
against real observations:

```bash
make audit-surface
```

Outputs:

```text
/tmp/liki-surface-field-audit.json
/tmp/liki-surface-field-audit.md
```

The matrix records each public field path, schema kind, description, required
state, nullable state, enum values, benchmark scenarios, empty observations,
wire bytes, and token estimate. It labels fields as:

- `keep: observed and product-relevant`
- `review: not observed`
- `review: sometimes empty`
- `review: large wire contribution`

The report is observational. It does not authorize deletion by itself; any
field removal still requires product review and a quality regression run.
