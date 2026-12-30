"""Counsel aggregate MCP server construction and tool registration."""

import os

from mcp.server import MCPServer

from counsel.build import build_id  # noqa: E402

# 工具层为 app.* 绝对导入包（无 sys.path 注入）。
from counsel.contracts import COUNSEL_TOOLS  # noqa: E402
from counsel.mcp_tool_adapter import add_contract_tool as _add_contract_tool  # noqa: E402
from counsel.natal.tools import natal_judgment as counsel  # noqa: E402
from counsel.runtime.policies import FREE_POLICY, SurfacePolicy

_CONTRACTS = {contract.name: contract for contract in COUNSEL_TOOLS}


def _add_input_helper_tools(server: MCPServer, policy: SurfacePolicy) -> None:
    """Register only the subject-building facts needed by counsel callers."""
    from counsel.mingligo_client import call
    from counsel.natal.tools.subject_candidates import subject_candidates

    implementations = {
        "time_now": lambda **arguments: call("time_now", arguments)["data"],
        "city_info": lambda **arguments: call("city_info", arguments)["data"],
        "subject_candidates": subject_candidates,
    }

    for contract in (
        _CONTRACTS["time_now"],
        _CONTRACTS["city_info"],
        _CONTRACTS["subject_candidates"],
    ):
        if contract.name not in policy.allowed_tools:
            continue
        _add_contract_tool(
            server,
            contract,
            implementations[contract.name],
        )


def _add_natal_tools(server: MCPServer, policy: SurfacePolicy) -> None:
    """Register the aggregate natal surface.

    Bazi/ziwei is an internal technique side, not a separate MCP surface. The
    chart shape and factor provenance keep the two sides fail-closed.
    """
    for name in (
        "bazi_yongshen",
        "natal_query",
        "natal_liunian_query",
        "natal_report_pack",
        "natal_chart",
        "natal_liupan",
        "natal_bond",
    ):
        if name not in policy.allowed_tools:
            continue
        contract = _CONTRACTS[name]

        def invoke_natal(_name=name, **arguments):
            if _name == "bazi_yongshen":
                return counsel.bazi_yongshen(subject=arguments["subject"])
            if _name == "natal_query":
                return counsel.natal_query(
                    subject=arguments["subject"],
                    life_topics=arguments["life_topics"],
                )
            if _name == "natal_liunian_query":
                from counsel.contracts.common import FlowWindow

                window = FlowWindow.model_validate(arguments["window"])
                return counsel.natal_liunian_query(
                    subject=arguments["subject"],
                    start_year=int(window.start.date[:4]),
                    year_count=window.count,
                    life_topics=arguments["life_topics"],
                )
            if _name == "natal_report_pack":
                from counsel.contracts.common import FlowWindow

                return counsel.natal_report_pack(
                    subject=arguments["subject"],
                    window=FlowWindow.model_validate(arguments["window"]),
                    life_topics=arguments["life_topics"],
                )

            from counsel.contracts.common import FlowWindow
            from counsel.contracts.natal import NatalSubjectsInput
            from counsel.natal.tools.chart_facts import natal_bond, natal_chart, natal_liupan

            if _name == "natal_chart":
                return natal_chart(
                    subject=arguments["subject"],
                )
            if _name == "natal_liupan":
                return natal_liupan(
                    subject=arguments["subject"],
                    window=FlowWindow.model_validate(arguments["window"]),
                )
            return natal_bond(subjects=NatalSubjectsInput.model_validate(arguments["subjects"]))

        _add_contract_tool(server, contract, invoke_natal)


def create_counsel_root_mcp(policy: SurfacePolicy = FREE_POLICY) -> MCPServer:
    """Create one Counsel MCP surface from the shared tool implementations."""
    server = MCPServer(
        name=os.environ.get("COUNSEL_MCP_SERVER_NAME", "hk.liki/counsel"),
        title=os.environ.get("COUNSEL_MCP_SERVER_TITLE", "Liki Counsel"),
        description="断语引擎：八字/紫微本命、起名、六爻与奇门能力聚合。",
        version=build_id(),
        instructions=(
            "Clients may compose tool arguments from explicit user facts and prior "
            "structured tool outputs; do not invent missing facts. For natal subjects, "
            "use subject_candidates when birth time is uncertain, ambiguous, near an "
            "hour boundary, or has multiple candidates; present candidates and wait for "
            "user confirmation. Once facts are explicit or confirmed, compose a valid "
            "subject without requiring a separate provenance token or digest."
        ),
        # Counsel tools are immutable per image and this stateless process does
        # not publish change events. A false-valued subscription bus keeps the
        # SDK from advertising listChanged or accepting listen streams.
        subscriptions=False,
    )
    _add_input_helper_tools(server, policy)
    _add_natal_tools(server, policy)
    _add_naming_tools(server, policy)
    _add_divination_tools(server, "liuyao", policy)
    _add_divination_tools(server, "qimen", policy)
    _add_fact_tools(server, policy)
    return server


def _add_divination_tools(server: MCPServer, domain: str, policy: SurfacePolicy) -> None:
    """Register the one-shot ask capability for a divination technique."""
    name = f"{domain}_ask"
    if domain == "liuyao" and "liuyao_qigua" in policy.allowed_tools:
        from counsel.divination.tools.liuyao_qigua import qigua

        _add_contract_tool(server, _CONTRACTS["liuyao_qigua"], qigua)

    if name not in policy.allowed_tools:
        return

    if domain == "liuyao":
        from counsel.divination.tools.liuyao_ask import ask

        def invoke_liuyao(**arguments):
            return ask(**arguments)
    else:
        from counsel.contracts.common import EventContext
        from counsel.divination.tools.qimen_ask import ask
        from counsel.time_resolution import resolve_standard_time

        def invoke_qimen(**arguments):
            context = EventContext.model_validate(arguments["context"])
            arguments["standard_time"] = resolve_standard_time(context.start)
            arguments["longitude"] = context.longitude
            arguments.pop("context", None)
            return ask(**arguments)

        invoke_liuyao = invoke_qimen

    _add_contract_tool(server, _CONTRACTS[name], invoke_liuyao)


def _naming_check(**arguments):
    """Evaluate names against the selected bazi yong/xi/ji plan."""
    from counsel.naming import evaluate_names

    return {
        "evaluations": evaluate_names(
            arguments["given_names"],
            arguments.get("selected_yongshen"),
            {
                "forbidden_chars": arguments.get("forbidden_chars") or [],
                "required_chars": arguments.get("required_chars") or [],
            },
        )
    }


def _add_naming_tools(server: MCPServer, policy: SurfacePolicy) -> None:
    """Register surname matching, character pools, composition, and checks."""
    from counsel.naming import (
        compose_names,
        lookup_char,
        match_surnames,
        pick_chars_by_selected_yongshen,
    )

    def _pick(**arguments):
        return pick_chars_by_selected_yongshen(
            arguments["selected_yongshen"],
            arguments.get("first_role", "yong"),
            arguments.get("second_role"),
            max_chars=arguments.get("max_chars", 100),
        )

    def _compose(first_chars, second_chars=None, max_names=100):
        return compose_names(first_chars, second_chars or [], max_names)

    def _char(char):
        return {"character": lookup_char(char)}

    implementations = {
        "naming_surname": match_surnames,
        "naming_pick": _pick,
        "naming_character": _char,
        "naming_compose": _compose,
        "naming_check": _naming_check,
    }
    for name, implementation in implementations.items():
        if name not in policy.allowed_tools:
            continue
        _add_contract_tool(server, _CONTRACTS[name], implementation)


def _add_fact_tools(server: MCPServer, policy: SurfacePolicy) -> None:
    """Register calendar and Feng Shui fact transactions."""
    from counsel.domain_facts import fengshui_ask, huangli_ask

    implementations = {
        "huangli_ask": huangli_ask,
        "fengshui_ask": fengshui_ask,
    }
    for name, implementation in implementations.items():
        if name not in policy.allowed_tools:
            continue
        _add_contract_tool(server, _CONTRACTS[name], implementation)
