"""Contract plumbing for the counsel MCP tool surface.

Product models are Pydantic models: the published MCP `inputSchema`, argument
validation, output validation, serialization and `outputSchema` all project from
one model. Canonical MingliGo facts instead use `JSONSchemaContract`, so the
synced upstream schema is likewise both the runtime validator and the published
wire contract.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any, TypeVar

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import AfterValidator, TypeAdapter
from pydantic.json_schema import GenerateJsonSchema
from pydantic_core import CoreSchema, core_schema

T = TypeVar("T")

#: JSON Schema keyword Pydantic does not project on its own.
_UNIQUE_ITEMS = "uniqueItems"
_RFC3339_FIXED_OFFSET_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}"
    r"(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)
# These constraints can also match a null instance, so `[null, T]` must stay a
# union instead of being compacted into a nullable type array.
_NULL_UNSAFE_SCHEMA_KEYWORDS = frozenset(
    {
        "const",
        "enum",
        "allOf",
        "anyOf",
        "oneOf",
        "not",
        "if",
        "then",
        "else",
        "$ref",
        "$dynamicRef",
    }
)
# Reader-facing metadata can remain beside a `$ref` so the field still explains
# itself without requiring the client to dereference the shared definition.
_REF_READER_METADATA = {"description", "title", "default", "examples"}
_UNSET = object()


class UniqueItems:
    """Annotate a list field with JSON Schema ``uniqueItems: true``."""

    def __get_pydantic_json_schema__(self, schema: Any, handler: Any) -> Any:
        schema = handler(schema)
        schema[_UNIQUE_ITEMS] = True
        return schema


def _reject_duplicates(values: list[Any]) -> list[Any]:
    seen: set[str] = set()
    for value in values:
        key = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
        if key in seen:
            raise ValueError("duplicate items are not allowed")
        seen.add(key)
    return values


#: ``unique_list[T]`` = ``list[T]`` with ``uniqueItems: true`` semantics.
unique_list = Annotated[list[T], UniqueItems(), AfterValidator(_reject_duplicates)]


class JSONSchemaContractValidationError(ValueError):
    """A runtime value failed its published JSON Schema contract."""

    def __init__(self, schema_name: str, errors: list[str]):
        self.schema_name = schema_name
        self.errors = errors
        super().__init__(f"{schema_name}: " + "; ".join(errors))


class JSONSchemaContract:
    """A contract whose published schema and runtime validator are one object.

    Product models still use Pydantic. Canonical domain views use this adapter
    so the schema synced from MingliGo is the single runtime and wire contract.
    """

    def __init__(
        self,
        schema_provider: Any,
        *,
        schema_name: str,
        description: str | None = None,
    ):
        self._schema_provider = schema_provider
        self._schema_name = schema_name
        self._description = description
        self._validator: Draft202012Validator | None = None

    def _base_schema(self) -> dict[str, Any]:
        schema = self._schema_provider()
        if not isinstance(schema, dict):
            raise TypeError(f"{self._schema_name} contract must be a JSON object schema")
        return schema

    def _contract_validator(self) -> Draft202012Validator:
        if self._validator is None:
            schema = self._base_schema()
            Draft202012Validator.check_schema(schema)
            self._validator = Draft202012Validator(
                schema,
                format_checker=FormatChecker(),
            )
        return self._validator

    @property
    def published_schema(self) -> dict[str, Any]:
        """Return a defensive copy for publication in `tools/list`."""
        schema = copy.deepcopy(self._base_schema())
        if self._description is not None and "description" not in schema:
            schema["description"] = self._description
        return schema

    def validate_python(self, value: Any) -> Any:
        errors = sorted(
            self._contract_validator().iter_errors(value),
            key=lambda error: [str(part) for part in error.absolute_path],
        )
        if errors:
            details = [
                f"{'.'.join(str(part) for part in error.absolute_path) or '$'}: "
                f"{error.message}"
                for error in errors
            ]
            raise JSONSchemaContractValidationError(self._schema_name, details)
        return value

    def dump_python(self, value: Any, **_options: Any) -> Any:
        """The upstream view is already JSON data; do not re-serialize it."""
        return value


class ProjectedJSONSchemaContract(JSONSchemaContract):
    """Project one canonical source schema into the public product schema.

    The source schema is validated first so an upstream contract break remains
    an error rather than being silently hidden by projection. The projected
    value is then validated against the schema that MCP clients see.
    """

    def __init__(
        self,
        source_schema_provider: Any,
        profile: Any,
        *,
        schema_name: str,
        description: str | None = None,
    ):
        super().__init__(
            lambda: share_repeated_object_schemas(
                profile.project_schema(source_schema_provider())
            ),
            schema_name=schema_name,
            description=description,
        )
        self._source_schema_provider = source_schema_provider
        self._profile = profile
        self._source_validator: Draft202012Validator | None = None

    @property
    def published_schema(self) -> dict[str, Any]:
        """Publish the projected schema with explicit product wording."""
        schema = super().published_schema
        if self._description is not None:
            schema["description"] = self._description
        return schema

    def _source_contract_validator(self) -> Draft202012Validator:
        if self._source_validator is None:
            schema = self._source_schema_provider()
            if not isinstance(schema, dict):
                raise TypeError(
                    f"{self._schema_name} source contract must be a JSON object schema"
                )
            Draft202012Validator.check_schema(schema)
            self._source_validator = Draft202012Validator(
                schema,
                format_checker=FormatChecker(),
            )
        return self._source_validator

    def validate_python(self, value: Any) -> Any:
        source_errors = sorted(
            self._source_contract_validator().iter_errors(value),
            key=lambda error: [str(part) for part in error.absolute_path],
        )
        if source_errors:
            details = [
                f"{'.'.join(str(part) for part in error.absolute_path) or '$'}: "
                f"{error.message}"
                for error in source_errors
            ]
            raise JSONSchemaContractValidationError(
                f"{self._schema_name}.source",
                details,
            )

        projected = self._profile.project_value(value)
        public_errors = sorted(
            self._contract_validator().iter_errors(projected),
            key=lambda error: [str(part) for part in error.absolute_path],
        )
        if public_errors:
            details = [
                f"{'.'.join(str(part) for part in error.absolute_path) or '$'}: "
                f"{error.message}"
                for error in public_errors
            ]
            raise JSONSchemaContractValidationError(
                f"{self._schema_name}.public",
                details,
            )
        return projected


def _validate_rfc3339_fixed_offset(value: str) -> str:
    """Require the RFC3339 fixed-offset form promised by published schemas."""
    if _RFC3339_FIXED_OFFSET_PATTERN.fullmatch(value) is None:
        raise ValueError("value must be an RFC3339 date-time with a fixed offset")
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("value must be a valid RFC3339 date-time") from exc
    return value


class RFC3339FixedOffsetDateTime:
    """A string carrying an RFC3339 date-time with an explicit fixed offset.

    Pydantic does not validate ``format: date-time`` annotations. This marker
    keeps the wire type a string while making runtime validation and the JSON
    Schema projection agree.
    """

    @classmethod
    def __get_pydantic_core_schema__(
        cls, _source: Any, _handler: Any
    ) -> CoreSchema:
        return core_schema.no_info_after_validator_function(
            _validate_rfc3339_fixed_offset,
            core_schema.str_schema(),
        )

    @classmethod
    def __get_pydantic_json_schema__(
        cls, _schema: Any, _handler: Any
    ) -> dict[str, Any]:
        return {
            "type": "string",
            "format": "date-time",
            "pattern": _RFC3339_FIXED_OFFSET_PATTERN.pattern,
        }


def _inline_refs(
    node: Any, defs: dict[str, Any], active: frozenset[str] = frozenset()
) -> Any:
    """Inline implementation model refs before publication-only compaction."""
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/$defs/"):
            name = ref.rsplit("/", 1)[-1]
            if name in active:
                raise ValueError(f"published schemas must be acyclic; {name!r} is recursive")
            target = json.loads(json.dumps(defs[name]))
            target.update({key: value for key, value in node.items() if key != "$ref"})
            return _inline_refs(target, defs, active | {name})
        return {key: _inline_refs(value, defs, active) for key, value in node.items()}
    if isinstance(node, list):
        return [_inline_refs(value, defs, active) for value in node]
    return node


def _normalize_nullable_any_of(node: Any) -> None:
    """Rewrite ``[null, T]`` unions to the equivalent compact ``type`` array."""
    if isinstance(node, dict):
        branches = node.get("anyOf")
        if isinstance(branches, list) and len(branches) == 2:
            non_null = None
            null_count = 0
            for branch in branches:
                if not isinstance(branch, dict):
                    continue
                if set(branch) == {"type"} and branch["type"] == "null":
                    null_count += 1
                    continue
                non_null = branch
            if null_count == 1 and isinstance(non_null, dict):
                kind = non_null.get("type")
                if (
                    isinstance(kind, str)
                    and kind != "null"
                    and not _NULL_UNSAFE_SCHEMA_KEYWORDS.intersection(non_null)
                ):
                    replacement = {
                        key: value for key, value in non_null.items() if key != "type"
                    }
                    replacement["type"] = ["null", kind]
                    replacement.update(
                        {
                            key: value
                            for key, value in node.items()
                            if key not in {"anyOf", "type"}
                        }
                    )
                    node.clear()
                    node.update(replacement)
        for value in node.values():
            _normalize_nullable_any_of(value)
    elif isinstance(node, list):
        for value in node:
            _normalize_nullable_any_of(value)


def _schema_key(schema: dict[str, Any]) -> str:
    canonical = json.dumps(schema, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()[:12]


def _enum_schema_key(schema: dict[str, Any]) -> str:
    reader_metadata = {"description", "title", "default", "examples"}
    comparable = {
        key: value for key, value in schema.items() if key not in reader_metadata
    }
    values = comparable.get("enum")
    if isinstance(values, list) and all(isinstance(value, str) for value in values):
        comparable["enum"] = sorted(values)
    return _schema_key(comparable)


def _collect_enum_schemas(node: Any, counts: dict[str, int]) -> None:
    if isinstance(node, dict):
        if "enum" in node:
            key = _enum_schema_key(node)
            counts[key] = counts.get(key, 0) + 1
        for value in node.values():
            _collect_enum_schemas(value, counts)
    elif isinstance(node, list):
        for value in node:
            _collect_enum_schemas(value, counts)


def _hoist_enum_schemas(
    node: Any,
    definitions: dict[str, Any],
    counts: dict[str, int],
) -> Any:
    """Replace exact repeated enum schemas with shared, resolvable ``$defs``."""
    if isinstance(node, dict):
        if "enum" in node and counts[_enum_schema_key(node)] >= 2:
            name = f"Enum_{_enum_schema_key(node)}"
            if name not in definitions:
                definition = {
                    key: value for key, value in node.items() if key != "description"
                }
                if isinstance(definition.get("enum"), list) and all(
                    isinstance(value, str) for value in definition["enum"]
                ):
                    definition["enum"] = sorted(definition["enum"])
                definitions[name] = definition
            ref: dict[str, Any] = {"$ref": f"#/$defs/{name}"}
            # Keep reader-facing metadata at the field itself so catalogs do not
            # have to dereference a ref merely to show why the field exists.
            for key in ("description", "title", "default", "examples"):
                if key in node:
                    ref[key] = node[key]
            return ref
        return {
            key: _hoist_enum_schemas(value, definitions, counts)
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [_hoist_enum_schemas(value, definitions, counts) for value in node]
    return node


def _object_schema_key(schema: dict[str, Any]) -> str | None:
    """Return the identity of an object schema, ignoring field-site metadata."""
    comparable = {
        key: value for key, value in schema.items() if key not in _REF_READER_METADATA
    }
    if comparable.get("type") != "object":
        return None
    return _schema_key(comparable)


def _collect_object_schemas(
    node: Any,
    path: str,
    counts: dict[str, list[tuple[str, dict[str, Any]]]],
) -> None:
    if not isinstance(node, dict):
        return
    key = _object_schema_key(node)
    if key is not None:
        counts.setdefault(key, []).append((path, node))
    for child_key, value in node.items():
        if isinstance(value, dict):
            _collect_object_schemas(value, f"{path}.{child_key}", counts)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                _collect_object_schemas(item, f"{path}[{index}]", counts)


def _hoist_object_schemas(
    node: Any,
    definitions: dict[str, Any],
    selected: dict[str, list[str]],
    path: str = "$",
) -> Any:
    """Replace repeated object schemas with shared, resolvable ``$defs``."""
    if not isinstance(node, (dict, list)):
        return node
    key = _object_schema_key(node) if isinstance(node, dict) else None
    if key in selected:
        if key not in definitions:
            definitions[key] = {
                definition_key: definition_value
                for definition_key, definition_value in node.items()
                if definition_key not in _REF_READER_METADATA
            }
        ref: dict[str, Any] = {"$ref": f"#/$defs/{key}"}
        for metadata_key in _REF_READER_METADATA:
            if metadata_key in node:
                ref[metadata_key] = node[metadata_key]
        return ref
    if isinstance(node, list):
        return [
            _hoist_object_schemas(value, definitions, selected, f"{path}[{index}]")
            for index, value in enumerate(node)
        ]
    return {
        node_key: _hoist_object_schemas(value, definitions, selected, f"{path}.{node_key}")
        for node_key, value in node.items()
    }


def _slim_published_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Apply semantics-preserving publication compaction to a flat schema.

    Runtime validation is owned by the Pydantic models; this only compactly
    represents the same JSON Schema. Repeated enum and object schemas are shared
    through ``$defs`` while field descriptions remain at the field site.
    """
    schema = copy.deepcopy(schema)
    _normalize_nullable_any_of(schema)
    counts: dict[str, int] = {}
    _collect_enum_schemas(schema, counts)
    existing = schema.pop("$defs", {})
    definitions = dict(existing)
    slim = _hoist_enum_schemas(schema, definitions, counts)
    object_counts: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    _collect_object_schemas(slim, "$", object_counts)
    candidates = []
    for object_key, occurrences in object_counts.items():
        unique_bytes = len(
            json.dumps(
                occurrences[0][1], ensure_ascii=False, separators=(",", ":")
            ).encode()
        )
        saved_bytes = unique_bytes * (len(occurrences) - 1)
        if unique_bytes >= 512 and saved_bytes >= 512:
            candidates.append((saved_bytes, object_key, occurrences))
    candidates.sort(reverse=True, key=lambda item: item[0])
    selected: dict[str, list[str]] = {}
    for _, object_key, occurrences in candidates:
        paths = [path for path, _ in occurrences]
        # A nested repetition is already removed when its enclosing repeated
        # object is shared; selecting both would make the replacement pass miss
        # the nested key inside the generated definition.
        if any(
            any(
                path == selected_path or path.startswith(f"{selected_path}.")
                for selected_path in selected_paths
            )
            for selected_paths in selected.values()
            for path in paths
        ):
            continue
        selected[object_key] = paths
    slim = _hoist_object_schemas(slim, definitions, selected)
    if definitions:
        slim["$defs"] = definitions
    return slim


def share_repeated_object_schemas(
    schema: dict[str, Any],
    *,
    min_schema_bytes: int = 128,
    min_saved_bytes: int = 256,
) -> dict[str, Any]:
    """Share exact repeated object schemas without changing their semantics.

    This is publication compaction for JSON Schema contracts that already have
    their own ``$defs``. The input schema is not mutated; field-site metadata
    stays on each ``$ref`` while the shared definition contains only assertions.
    """
    published = copy.deepcopy(schema)
    occurrences: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    _collect_object_schemas(published, "$", occurrences)

    def is_top_level_definition(path: str) -> bool:
        prefix = "$.$defs."
        if not path.startswith(prefix):
            return False
        return "." not in path[len(prefix):]

    candidates: list[tuple[int, str, list[tuple[str, dict[str, Any]]]]] = []
    for key, all_sites in occurrences.items():
        # Preserve the semantic names of top-level definitions. Repeated
        # structures nested inside them are still eligible for sharing.
        sites = [
            site for site in all_sites
            if not is_top_level_definition(site[0])
        ]
        if len(sites) < 2:
            continue
        schema_bytes = len(
            json.dumps(sites[0][1], ensure_ascii=False, separators=(",", ":")).encode()
        )
        saved_bytes = schema_bytes * (len(sites) - 1)
        if schema_bytes >= min_schema_bytes and saved_bytes >= min_saved_bytes:
            candidates.append((saved_bytes, key, sites))

    def paths_overlap(left: str, right: str) -> bool:
        return (
            left == right
            or left.startswith(f"{right}.")
            or right.startswith(f"{left}.")
        )

    candidates.sort(reverse=True, key=lambda item: item[0])
    selected_paths: set[str] = set()
    selected_keys: set[str] = set()
    definitions: dict[str, Any] = {}
    paths_by_key: dict[str, list[str]] = {}
    for _saved_bytes, key, sites in candidates:
        paths = [path for path, _ in sites]
        if any(
            paths_overlap(path, selected_path)
            for selected_path in selected_paths
            for path in paths
        ):
            continue
        selected_keys.add(key)
        selected_paths.update(paths)
        paths_by_key[key] = paths
        definitions[key] = {
            definition_key: definition_value
            for definition_key, definition_value in sites[0][1].items()
            if definition_key not in _REF_READER_METADATA
        }
    if not selected_keys:
        return published

    selected_by_path = {
        path: key
        for key, paths in paths_by_key.items()
        for path in paths
    }

    def replace(node: Any, path: str) -> Any:
        if not isinstance(node, (dict, list)):
            return node
        key = _object_schema_key(node) if isinstance(node, dict) else None
        selected_definition = selected_by_path.get(path)
        if selected_definition is not None:
            if key != selected_definition:
                raise ValueError(f"inconsistent schema at shared path: {path}")
            ref: dict[str, Any] = {"$ref": f"#/$defs/{key}"}
            for metadata_key in _REF_READER_METADATA:
                if metadata_key in node:
                    ref[metadata_key] = node[metadata_key]
            return ref
        if isinstance(node, list):
            return [
                replace(value, f"{path}[{index}]")
                for index, value in enumerate(node)
            ]
        return {
            node_key: replace(value, f"{path}.{node_key}")
            for node_key, value in node.items()
        }

    replaced = replace(published, "$")
    # `replace()` operates on a detached copy of `$defs`, while new shared
    # definitions are accumulated separately. Merge both: retain semantic
    # definition names and their nested refs, then add shared definitions.
    replaced_defs = replaced.pop("$defs", {})
    replaced_defs.update(definitions)
    replaced["$defs"] = replaced_defs
    return replaced


class ContractSchema(GenerateJsonSchema):
    """Pydantic's generator, restricted to what a published tool schema needs.

    Field titles and derived model titles are implementation noise for a tool
    schema, so only a model that declares ``ConfigDict(title=...)`` keeps one, and
    ``default: null`` is dropped because an optional contract field means
    "absent" rather than "send null".
    """

    def field_title_should_be_set(self, schema: Any) -> bool:
        return False

    def model_schema(self, schema: Any, **kwargs: Any) -> Any:  # type: ignore[override]
        json_schema = super().model_schema(schema, **kwargs)
        model = schema.get("cls")
        explicit = (getattr(model, "model_config", None) or {}).get("title")
        if json_schema.get("title") != explicit:
            json_schema.pop("title", None)
        return json_schema

    def default_schema(self, schema: Any) -> Any:
        json_schema = super().default_schema(schema)
        if json_schema.get("default", _UNSET) is None:
            json_schema.pop("default")
        return json_schema


def emit_schema(annotation: Any, *, description: str | None = None) -> dict[str, Any]:
    """Project a Pydantic annotation to its published JSON Schema.

    ``description`` exists because Pydantic v2 cannot attach a description to a
    model itself, and a tool output schema has no field to hang one on; the
    generator is the only place that can add it after the fact.
    """
    adapter = TypeAdapter(annotation)
    schema = adapter.json_schema(schema_generator=ContractSchema)
    defs = schema.pop("$defs", {})
    schema = _inline_refs(schema, defs)
    # Branches are inlined for MCP clients. A Pydantic discriminator mapping
    # would then point to model definitions that are no longer published, so
    # keep the standard `oneOf` and let branch `const` values discriminate.
    if "discriminator" in schema and "oneOf" in schema:
        schema.pop("discriminator")
    # MCP tool input schemas must be typed objects. A union whose branches are
    # all objects projects as bare anyOf; decorate it with the common object
    # type while preserving branch-specific properties and required sets.
    branches = schema.get("anyOf") or schema.get("oneOf")
    if "type" not in schema and branches and all(
        isinstance(branch, dict) and branch.get("type") == "object"
        for branch in branches
    ):
        schema["type"] = "object"
        # Top-level tool arguments are exactly one object branch. `oneOf` makes
        # that exclusivity visible to external clients; nested field unions can
        # continue to use Pydantic's anyOf projection. The root has no
        # properties of its own, so branch-level `additionalProperties: false`
        # must own extra-field rejection; a root-level copy would reject every
        # branch property under JSON Schema semantics.
        if "anyOf" in schema:
            schema["oneOf"] = schema.pop("anyOf")
    schema = _slim_published_schema(schema)
    if description is not None and "description" not in schema:
        schema["description"] = description
    return schema


@dataclass
class ToolContract:
    """One MCP tool: description plus the models that own its wire contract.

    Most counsel tools are deterministic, side-effect-free computations over
    their arguments, so ``annotations`` defaults to readOnly + idempotent.
    Event-creating tools (notably auto Liuyao casting) override idempotent to
    false at the contract that owns the semantics.
    """

    name: str
    description: str
    input: Any
    output: Any = None
    output_description: str | None = None
    annotations: dict[str, Any] = field(default_factory=lambda: {
        "readOnlyHint": True,
        "idempotentHint": True,
    })
    _input_schema: dict[str, Any] | None = field(default=None, init=False, repr=False)
    _output_schema: dict[str, Any] | None = field(default=None, init=False, repr=False)

    @property
    def input_schema(self) -> dict[str, Any]:
        if self._input_schema is None:
            self._input_schema = emit_schema(self.input)
        return self._input_schema

    @property
    def output_schema(self) -> dict[str, Any] | None:
        if self.output is None:
            return None
        published = getattr(self.output, "published_schema", None)
        if isinstance(published, dict):
            if self._output_schema is None:
                self._output_schema = copy.deepcopy(published)
                if self.output_description is not None and "description" not in self._output_schema:
                    self._output_schema["description"] = self.output_description
            return self._output_schema
        if self._output_schema is None:
            self._output_schema = emit_schema(self.output, description=self.output_description)
        return self._output_schema
