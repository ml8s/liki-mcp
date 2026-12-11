"""Adapt typed product and upstream contracts to the Python MCP SDK.

Product models in :mod:`counsel.contracts` own their Pydantic schema and
runtime validation. Canonical MingliGo views own the synced JSON Schema and use
the same document for publication and result validation.
"""

from __future__ import annotations

import copy
import inspect
import json
import time
import types
from typing import Annotated, Any, Union, get_args, get_origin

import anyio
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError, create_model

from counsel.contracts.schema import JSONSchemaContract, JSONSchemaContractValidationError
from counsel.metrics import observe_tool_request
from counsel.mingligo_client import MingligoAPIError
from counsel.natal.tools.errors import LikiToolError

#: Sentinel for "argument not supplied", so absent optionals stay absent instead
#: of being sent as ``None`` (the tool implementations distinguish the two).
_UNSET = object()


def _metric_domain(tool: str) -> str:
    if tool.startswith(("bazi_", "ziwei_", "liuyao_", "qimen_", "naming_")):
        return tool.split("_", 1)[0]
    if tool.startswith("natal_"):
        return "natal"
    if tool in {"huangli_ask", "fengshui_ask"}:
        return tool.rsplit("_", 1)[0]
    return "aggregate"


def _metric_status(error: BaseException | None) -> str:
    if error is None:
        return "success"
    if isinstance(error, ToolError):
        message = str(error)
        if message.startswith("invalid_arguments:"):
            return "invalid_arguments"
        if message.startswith("invalid_result:"):
            return "invalid_result"
        if message.startswith("mingligo_dependency_failed:"):
            return "mingligo_dependency_failed"
        return "tool_failed"
    return "unhandled_exception"


class RawToolArguments(BaseModel):
    """Carry the declared arguments verbatim; the contract model owns validation."""

    model_config = ConfigDict(extra="allow", arbitrary_types_allowed=True)

    def model_dump_one_level(self) -> dict[str, Any]:
        arguments = {
            field_info.alias or field_name: getattr(self, field_name)
            for field_name, field_info in type(self).model_fields.items()
        }
        arguments.update(self.__pydantic_extra__ or {})
        return arguments


def tool_argument_model(contract: Any) -> type[RawToolArguments]:
    """Build the SDK argument carrier from the contract's declared fields.

    The carrier only transports values. Every declared field is optional at the
    SDK layer so missing required fields reach :func:`validate_arguments` and
    return the contract's stable ``invalid_arguments`` error instead of a raw
    Pydantic SDK validation message.
    """
    fields = {}
    for name, _info in _input_model_fields(contract).items():
        fields[name] = (Any, _UNSET)
    return create_model(
        f"{contract.name}_Arguments",
        __base__=RawToolArguments,
        **fields,
    )


def validate_arguments(contract: Any, arguments: dict) -> None:
    """Validate tool arguments at the boundary with the contract's Pydantic model."""
    try:
        TypeAdapter(contract.input).validate_python(arguments)
    except ValidationError as exc:
        annotation = contract.input
        if get_origin(annotation) is Annotated:
            annotation = get_args(annotation)[0]
        if get_origin(annotation) in (types.UnionType, Union):
            errors = exc.errors()
            if len(errors) == 1 and errors[0].get("type") == "union_tag_not_found":
                raise ToolError(
                    "invalid_arguments: mode: Field required; choose one documented mode"
                ) from exc
            if len(errors) > 3:
                raise ToolError(
                    "invalid_arguments: input: no schema branch matched; "
                    "provide exactly one documented alternative"
                ) from exc
        details = []
        for error in exc.errors():
            path = ".".join(str(part) for part in error["loc"]) or "$"
            details.append(f"{path}: {error['msg']}")
        raise ToolError("invalid_arguments: " + "; ".join(details)) from exc


def _input_model_fields(contract: Any) -> dict[str, Any]:
    """Declared input fields; for a union input, the union of branch fields.

    The carrier only transports values — the union itself decides which branch
    (and therefore which required fields) applies during boundary validation.
    """
    annotation = contract.input
    if get_origin(annotation) is Annotated:
        annotation = get_args(annotation)[0]
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return dict(annotation.model_fields)
    if isinstance(annotation, types.UnionType):
        fields: dict[str, Any] = {}
        for member in annotation.__args__:
            if isinstance(member, type) and issubclass(member, BaseModel):
                for name, _info in member.model_fields.items():
                    # A top-level union's branch fields are not independently
                    # required. The contract model validates discriminator and
                    # branch requirements after the SDK carrier accepts the call.
                    fields.setdefault(name, _UNSET)
        return fields
    return {}


def tool_signature(contract: Any) -> inspect.Signature:
    """Synthesize an explicit signature for the generic MCP handler."""
    parameters: list[inspect.Parameter] = []
    for name, _info in _input_model_fields(contract).items():
        if not name.isidentifier() or inspect.iskeyword(name):
            raise ValueError(f"MCP tool parameter is not a Python identifier: {name!r}")
        parameters.append(
            inspect.Parameter(
                name,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation=Any,
                default=None,
            )
        )
    return inspect.Signature(parameters, return_annotation=Any)


def add_contract_tool(server: MCPServer, contract: Any, invoke) -> None:
    """Register one contract tool: typed input in, validated data out.

    ``invoke`` 是类型化纯函数，签名为 ``(**kwargs) -> Any``：边界先做入参
    校验（contract.input），以关键字实参直通调用（不做二次 dict 拆包），
    再做输出校验（contract.output，对齐 MingliGo wire DTO 的 output validation）
    后才作为工具结果发布。
    """

    async def handler(**actual):
        arguments = {key: value for key, value in actual.items() if value is not _UNSET}
        started = time.perf_counter()
        terminal_error: BaseException | None = None
        # The model is the gate, not a coercion step: the raw arguments are what
        # the tool implementations receive, exactly as the JSON-schema boundary
        # behaved before.
        try:
            validate_arguments(contract, arguments)
            output = output_adapter
            try:
                result = await anyio.to_thread.run_sync(lambda: invoke(**arguments))
            except (ValueError, LikiToolError) as exc:
                raise ToolError(f"tool_failed: {exc}") from exc
            except MingligoAPIError as exc:
                raise ToolError(f"mingligo_dependency_failed: {exc}") from exc
            if output is not None:
                try:
                    validated = output.validate_python(result)
                    if isinstance(output_adapter, JSONSchemaContract):
                        result = validated
                except (ValidationError, JSONSchemaContractValidationError) as exc:
                    if isinstance(exc, JSONSchemaContractValidationError):
                        details = "; ".join(exc.errors)
                    else:
                        details = "; ".join(
                            ".".join(str(part) for part in error["loc"]) or "$"
                            for error in exc.errors()
                        )
                    raise ToolError(f"invalid_result: {details}") from exc
            if isinstance(output_adapter, JSONSchemaContract):
                # JSON Schema contracts may return a deterministic product
                # projection; it is already canonical JSON data.
                serialized = output_adapter.dump_python(result)
            else:
                serialized = (
                    output_adapter.dump_python(result, mode="json", warnings=False)
                    if output_adapter is not None
                    else None
                )
            if serialized is not None:
                text = json.dumps(
                    serialized,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            else:
                text = None
            content = [TextContent(type="text", text=text)] if text is not None else []
            return CallToolResult(content=content, structured_content=result)
        except Exception as exc:
            terminal_error = exc
            raise
        finally:
            observe_tool_request(
                contract.name,
                _metric_domain(contract.name),
                _metric_status(terminal_error),
                time.perf_counter() - started,
            )

    output_adapter = (
        contract.output
        if isinstance(contract.output, JSONSchemaContract)
        else TypeAdapter(contract.output)
        if contract.output is not None
        else None
    )

    handler.__signature__ = tool_signature(contract)

    server.add_tool(
        handler,
        name=contract.name,
        description=contract.description,
        annotations=ToolAnnotations(**contract.annotations),
    )
    registered = server._tool_manager.get_tool(contract.name)  # noqa: SLF001 - SDK has no schema setter
    if registered is None:
        raise RuntimeError(f"MCP tool was not registered: {contract.name}")
    registered.fn_metadata.arg_model = tool_argument_model(contract)
    if contract.output is not None:
        # The SDK can only validate Pydantic-readable output models. Canonical
        # JSON Schema contracts were validated by the boundary above, so hand
        # the SDK its advertised schema without a second adapter.
        registered.fn_metadata.output_model = (
            None if isinstance(contract.output, JSONSchemaContract) else contract.output
        )
        registered.fn_metadata.output_schema = copy.deepcopy(contract.output_schema)
    registered.parameters = copy.deepcopy(contract.input_schema)
