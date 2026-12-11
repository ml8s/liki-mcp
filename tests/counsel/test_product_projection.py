"""Tests for the canonical-to-product projection boundary."""

import pytest

from counsel.contracts.product_projection import (
    PRODUCT_DROP_FIELDS,
    project_schema,
    project_value,
)
from counsel.contracts.schema import (
    JSONSchemaContractValidationError,
    ProjectedJSONSchemaContract,
)


def test_projection_removes_the_same_schema_and_value_fields():
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["name", "evidence", "rule_basis"],
        "properties": {
            "name": {"type": "string"},
            "evidence": {"type": "string"},
            "rule_basis": {"type": "string"},
        },
    }
    value = {
        "name": "fact",
        "evidence": "source",
        "rule_basis": "derivation",
    }

    projected_schema = project_schema(schema)
    projected_value = project_value(value)

    assert projected_schema["required"] == ["name"]
    assert set(projected_schema["properties"]) == {"name"}
    assert projected_value == {"name": "fact"}
    assert schema["required"] == ["name", "evidence", "rule_basis"]
    assert value == {
        "name": "fact",
        "evidence": "source",
        "rule_basis": "derivation",
    }


def test_projection_traverses_arrays_and_nested_objects():
    schema = {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "basis"],
                    "properties": {
                        "id": {"type": "string"},
                        "basis": {"type": "string"},
                    },
                },
            }
        },
    }
    value = {"items": [{"id": "one", "basis": "quote"}, {"id": "two", "basis": "quote"}]}

    assert project_value(value) == {"items": [{"id": "one"}, {"id": "two"}]}
    item = project_schema(schema)["properties"]["items"]["items"]
    assert item["required"] == ["id"]
    assert set(item["properties"]) == {"id"}


def test_projected_contract_validates_source_then_public_result():
    source = {
        "type": "object",
        "additionalProperties": False,
        "required": ["name", "evidence"],
        "properties": {
            "name": {"type": "string"},
            "evidence": {"type": "string"},
        },
    }
    contract = ProjectedJSONSchemaContract(
        lambda: source,
        lambda: project_schema(source),
        project_value,
        schema_name="test.product",
    )

    assert contract.validate_python({"name": "fact", "evidence": "source"}) == {
        "name": "fact"
    }
    with pytest.raises(JSONSchemaContractValidationError, match="test.product.source"):
        contract.validate_python({"name": "fact"})


def test_projection_drop_set_is_explicit():
    assert PRODUCT_DROP_FIELDS == frozenset(
        {"evidence", "basis", "rule_basis", "self_he_basis", "root_refs"}
    )
