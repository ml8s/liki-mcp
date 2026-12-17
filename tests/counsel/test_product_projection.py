"""Tests for path-scoped canonical-to-product projection."""

import pytest

from counsel.contracts.product_projection import (
    ARRAY,
    DropPath,
    ProjectionProfile,
)
from counsel.contracts.schema import (
    JSONSchemaContractValidationError,
    ProjectedJSONSchemaContract,
)


def test_projection_removes_the_same_schema_and_value_paths():
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["name", "basis", "items"],
        "properties": {
            "name": {"type": "string"},
            "basis": {"type": "string"},
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "basis"],
                    "properties": {
                        "id": {"type": "string"},
                        "basis": {"type": "string"},
                        "unrelated_basis": {"type": "string"},
                    },
                },
            },
        },
    }
    value = {
        "name": "fact",
        "basis": "source",
        "items": [
            {"id": "one", "basis": "quote", "unrelated_basis": "keep"},
            {"id": "two", "basis": "quote", "unrelated_basis": "keep"},
        ],
    }
    profile = ProjectionProfile(
        name="test.product",
        drop_paths=(
            DropPath(("basis",)),
            DropPath(("items", ARRAY, "basis")),
        ),
    )

    projected_schema = profile.project_schema(schema)
    projected_value = profile.project_value(value)

    assert projected_schema["required"] == ["name", "items"]
    assert set(projected_schema["properties"]) == {"name", "items"}
    item = projected_schema["properties"]["items"]["items"]
    assert item["required"] == ["id"]
    assert set(item["properties"]) == {"id", "unrelated_basis"}

    assert projected_value == {
        "name": "fact",
        "items": [
            {"id": "one", "unrelated_basis": "keep"},
            {"id": "two", "unrelated_basis": "keep"},
        ],
    }
    assert schema["required"] == ["name", "basis", "items"]
    assert value["items"][0]["basis"] == "quote"


def test_projection_resolves_refs_and_one_of_branches():
    schema = {
        "type": "object",
        "oneOf": [
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["mode", "data"],
                "properties": {
                    "mode": {"const": "one"},
                    "data": {"$ref": "#/$defs/Data"},
                },
            },
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["mode"],
                "properties": {"mode": {"const": "two"}},
            },
        ],
        "$defs": {
            "Data": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "basis"],
                "properties": {
                    "name": {"type": "string"},
                    "basis": {"type": "string"},
                },
            }
        },
    }
    profile = ProjectionProfile(
        name="test.union",
        drop_paths=(DropPath(("data", "basis"), optional=True),),
    )

    projected = profile.project_schema(schema)
    data = projected["$defs"]["Data"]
    assert data["required"] == ["name"]
    assert set(data["properties"]) == {"name"}


def test_required_missing_path_fails_closed():
    profile = ProjectionProfile(
        name="test.missing",
        drop_paths=(DropPath(("missing", "basis")),),
    )
    with pytest.raises(ValueError, match="projection path not found"):
        profile.project_schema({"type": "object", "properties": {}})

    with pytest.raises(ValueError, match="projection value path not found"):
        profile.project_value({"name": "fact"})


def test_nullable_array_item_path_is_skipped_without_partial_application():
    profile = ProjectionProfile(
        name="test.nullable-array",
        drop_paths=(DropPath(("group", ARRAY, "basis"), optional=True),),
    )

    value = {"name": "fact", "group": None}
    assert profile.project_value(value) == {"name": "fact", "group": None}
    assert value["group"] is None


def test_redundant_paths_are_rejected():
    with pytest.raises(ValueError, match="redundant drop paths"):
        ProjectionProfile(
            name="test.redundant",
            drop_paths=(
                DropPath(("item", "basis")),
                DropPath(("item", "basis", ARRAY, "basis")),
            ),
        )


def test_projected_contract_validates_source_then_public_result():
    source = {
        "type": "object",
        "additionalProperties": False,
        "required": ["name", "basis"],
        "properties": {
            "name": {"type": "string"},
            "basis": {"type": "string"},
        },
    }
    contract = ProjectedJSONSchemaContract(
        lambda: source,
        ProjectionProfile(
            name="test.product",
            drop_paths=(DropPath(("basis",)),),
        ),
        schema_name="test.product",
    )

    assert contract.validate_python({"name": "fact", "basis": "source"}) == {
        "name": "fact"
    }
    with pytest.raises(JSONSchemaContractValidationError, match="test.product.source"):
        contract.validate_python({"name": "fact"})


def test_repeated_object_sharing_preserves_named_definitions():
    from counsel.contracts.schema import share_repeated_object_schemas

    schema = {
        "type": "object",
        "additionalProperties": False,
        "$defs": {
            "NamedOutput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "basis"],
                "properties": {
                    "name": {"type": "string"},
                    "basis": {
                        "type": "object",
                        "required": ["source", "quote"],
                        "properties": {
                            "source": {"type": "string"},
                            "quote": {"type": "string"},
                        },
                    },
                },
            }
        },
        "properties": {
            "one": {"$ref": "#/$defs/NamedOutput"},
            "two": {"$ref": "#/$defs/NamedOutput"},
        },
    }

    projected = share_repeated_object_schemas(schema)
    assert "NamedOutput" in projected["$defs"]
    assert set(projected["$defs"]) == {"NamedOutput"}
    assert projected["properties"]["one"]["$ref"] == "#/$defs/NamedOutput"
    assert projected["properties"]["two"]["$ref"] == "#/$defs/NamedOutput"
    assert schema["$defs"]["NamedOutput"]["properties"]["basis"]["required"] == [
        "source", "quote",
    ]
