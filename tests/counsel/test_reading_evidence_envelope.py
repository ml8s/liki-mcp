"""Contract tests for the shared reading evidence envelope."""

import json
from pathlib import Path

from counsel.contracts import COUNSEL_TOOLS

GLOBAL_SOURCE_KINDS = {"chart", "analysis", "factor", "assertion"}


def _evidence_schema(tool_name: str) -> dict:
    contract = next(contract for contract in COUNSEL_TOOLS if contract.name == tool_name)
    return contract.output_schema["properties"]["evidence"]["items"]


def test_reading_evidence_uses_the_shared_envelope():
    expected_fields = {"id", "source_kind", "source_ref", "layer", "fact"}
    observed_kinds: set[str] = set()

    for tool_name in ("liuyao_ask", "qimen_ask"):
        schema = _evidence_schema(tool_name)
        assert set(schema["properties"]) == expected_fields
        assert schema["properties"]["source_ref"]["type"] == "string"
        assert schema["properties"]["source_ref"]["minLength"] == 1

        kinds = set(schema["properties"]["source_kind"]["enum"])
        assert kinds
        assert kinds <= GLOBAL_SOURCE_KINDS
        observed_kinds |= kinds

    assert observed_kinds == GLOBAL_SOURCE_KINDS


def test_reading_fact_stays_a_generic_json_value():
    for tool_name in ("liuyao_ask", "qimen_ask"):
        fact = _evidence_schema(tool_name)["properties"]["fact"]
        assert fact == {}


def test_public_schemas_do_not_reintroduce_fact_ref_or_type_registries():
    for contract in COUNSEL_TOOLS:
        assert "fact_ref" not in json.dumps(
            contract.output_schema,
            ensure_ascii=False,
        )

    for path in (Path(__file__).parents[2] / "counsel" / "contracts").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "QIMEN_FACT_TYPES" not in source
        assert "LIUYAO_FACT_TYPES" not in source
