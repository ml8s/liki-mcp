"""Tests for the public-surface field necessity audit."""

from scripts.audit_surface_fields import (
    audit_fields,
    is_empty,
    markdown,
    path_string,
    summarize,
    values_at,
)


class _Contract:
    def __init__(self, name, output_schema):
        self.name = name
        self.output_schema = output_schema


def test_path_string_and_values_at_handle_arrays_and_missing():
    assert path_string(()) == "$"
    assert path_string(("bazi", "pillars", "*")) == "$.bazi.pillars[*]"
    value = {"bazi": {"pillars": [{"gan": "甲"}, {"gan": "乙"}]}}
    assert values_at(value, ("bazi", "pillars", "*", "gan")) == ["甲", "乙"]
    assert values_at(value, ("missing", "field")) == []
    assert is_empty(None)
    assert is_empty([])


def test_audit_fields_inventories_observed_and_absent_fields():
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["name", "evidence"],
        "properties": {
            "name": {"type": "string", "description": "stable name"},
            "evidence": {
                "type": "array",
                "description": "supporting evidence",
                "items": {
                    "type": "object",
                    "required": ["id"],
                    "properties": {"id": {"type": "string"}},
                },
            },
            "optional_note": {"type": "string"},
        },
    }
    benchmark = {
        "scenarios": [
            {
                "calls": [
                    {
                        "tool": "probe",
                        "scenario": "probe",
                        "structured_content": {
                            "name": "fact",
                            "evidence": [{"id": "one"}],
                        },
                    }
                ]
            }
        ]
    }
    records = audit_fields(
        contracts=[_Contract("probe", schema)],
        benchmark=benchmark,
    )
    by_path = {record["path"]: record for record in records}
    assert set(by_path) == {
        "$", "$.name", "$.evidence", "$.evidence[*]",
        "$.evidence[*].id", "$.optional_note",
    }
    assert by_path["$"]["recommendation"] == "keep: root product envelope"
    assert by_path["$"]["wire_bytes"] > 0
    assert by_path["$"]["present_scenario_count"] == 1
    assert by_path["$"]["empty_scenario_count"] == 0
    assert by_path["$.name"]["required"] is True
    assert by_path["$.name"]["recommendation"] == "keep: observed and product-relevant"
    assert by_path["$.evidence[*].id"]["present_scenario_count"] == 1
    assert by_path["$.optional_note"]["present_scenario_count"] == 0
    assert by_path["$.optional_note"]["recommendation"] == "review: not observed"


def test_summarize_counts_review_candidates():
    records = [
        {"tool": "one", "path": "$", "wire_bytes": 10,
         "present_scenario_count": 1, "empty_scenario_count": 0,
         "recommendation": "keep: root product envelope"},
        {"tool": "one", "path": "$.large", "wire_bytes": 600,
         "present_scenario_count": 1, "empty_scenario_count": 0,
         "recommendation": "review: large wire contribution"},
        {"tool": "one", "path": "$.absent", "wire_bytes": 0,
         "present_scenario_count": 0, "empty_scenario_count": 0,
         "recommendation": "review: not observed"},
    ]
    summary = summarize(records)
    assert summary == {
        "tool_count": 1,
        "field_count": 3,
        "wire_bytes": 610,
        "review_count": 2,
        "not_observed_count": 1,
        "sometimes_empty_count": 0,
        "large_count": 1,
    }


def test_markdown_does_not_repeat_kind_as_status():
    records = [{
        "tool": "probe",
        "path": "$.value",
        "kind": "string",
        "wire_bytes": 1,
        "empty_scenario_count": 0,
        "present_scenario_count": 0,
        "estimated_tokens": 1,
        "recommendation": "review: not observed",
    }]
    summary = summarize(records)
    document = markdown(records, summary)
    assert "| `probe` | `$.value` | `string` | 1 | `string` |" not in document
    assert "| `probe` | `$.value` | `string` | 1 |" in document
