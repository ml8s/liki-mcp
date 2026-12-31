#!/usr/bin/env python3
"""Benchmark the real MCP surface for context size and task-level quality.

The benchmark intentionally uses an already-running free MCP endpoint. It does
not synthesize results, does not compare against full canonical payloads, and
does not infer quality from an LLM. Quality here means deterministic contract
and domain-fact checks for representative user tasks.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import statistics
import time
from collections.abc import Callable
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from mcp import Client

_CJK = re.compile(r"[\u3000-\u9fff\uf900-\ufaff\uff00-\uffef]")
_DEFAULT_URL = "http://127.0.0.1:18095/free/mcp"
_SUBJECT = {
    "standard_time": "2000-09-20T08:30:00+08:00",
    "longitude": 118.5,
    "gender": "female",
}
_SECOND_SUBJECT = {
    "standard_time": "1992-08-15T15:30:00+08:00",
    "longitude": 116.4,
    "gender": "female",
}
_UNRESOLVED_SUBJECT = {
    "standard_time": "1984-02-15T08:00:00+08:00",
    "longitude": 123.75,
    "gender": "male",
}
_EVENT_CONTEXT = {
    "date": "2026-10-01",
    "time": "10:00",
    "timezone": "Asia/Shanghai",
}
_QIMEN_ADVERSE_CONTEXT = {
    "date": "2026-02-28",
    "time": "16:00",
    "timezone": "Asia/Shanghai",
}
_DATE_CONTEXT = {"date": "2026-10-01", "timezone": "Asia/Shanghai"}


def estimate_tokens(value: Any) -> int:
    """Return a deterministic token estimate without requiring a vendor SDK.

    CJK characters usually tokenize near one token per character. Other text is
    approximated at four bytes/characters per token. This is explicitly an
    estimate, not an OpenAI-compatible tokenizer result.
    """

    text = value if isinstance(value, str) else canonical_json(value)
    cjk = len(_CJK.findall(text))
    other = max(len(text) - cjk, 0)
    return cjk + max(math.ceil(other / 4), 1 if text else 0)


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def schema_errors(schema: dict[str, Any], value: Any) -> list[str]:
    return [
        f"{'.'.join(str(part) for part in error.absolute_path) or '$'}: {error.message}"
        for error in Draft202012Validator(
            schema,
            format_checker=FormatChecker(),
        ).iter_errors(value)
    ]


def _require(result: dict[str, Any], path: tuple[Any, ...]) -> Any:
    current: Any = result
    for key in path:
        if not isinstance(current, dict) or key not in current:
            raise ValueError(f"missing field: {'.'.join(str(part) for part in path)}")
        current = current[key]
    return current


def _nonempty(value: Any, label: str) -> list[str]:
    if value is None or value == [] or value == {} or value == "":
        return [f"empty field: {label}"]
    return []


def _assertions_are_consistent(result: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    for side in ("bazi", "ziwei"):
        side_result = _require(result, (side,))
        assertions = _require(side_result, ("assertions",))
        ids = [item.get("assertion_id") for item in assertions]
        if any(not item for item in ids):
            failures.append(f"empty assertion id: {side}")
        if len(ids) != len(set(ids)):
            failures.append(f"duplicate assertion id: {side}")
        counts = _require(side_result, ("counts",))
        if counts.get("returned") != len(assertions):
            failures.append(f"counts.returned mismatch: {side}")
        topics = {
            topic
            for assertion in assertions
            for topic in assertion.get("life_topics", [])
        }
        if not topics <= {"career"}:
            failures.append(f"unexpected life topic: {side}")
    return failures


def _report_pack_is_consistent(result: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    digest = _require(result, ("natal_chart_digest",))
    if digest != _require(result, ("chart", "natal_chart_digest")):
        failures.append("chart digest mismatch")
    if digest != _require(result, ("natal", "natal_chart_digest")):
        failures.append("natal digest mismatch")
    topics = [item.get("topic") for item in _require(result, ("evidence_index",))]
    if topics != ["career", "wealth"]:
        failures.append(f"unexpected evidence topics: {topics}")
    for topic in _require(result, ("evidence_index",)):
        natal_ids = {
            side: len(topic[f"natal_{side}_assertion_ids"])
            for side in ("bazi", "ziwei")
        }
        packed = {
            side: len(
                [
                    item
                    for item in _require(result, ("natal", side, "assertions"))
                    if topic["topic"] in item.get("life_topics", [])
                ]
            )
            for side in ("bazi", "ziwei")
        }
        if natal_ids != packed:
            failures.append(f"evidence index mismatch: {topic['topic']}")
    if not isinstance(_require(result, ("degradations",)), list):
        failures.append("degradations must be an array")
    return failures


TASK_QUALITY: dict[str, Callable[[list[dict[str, Any]]], list[str]]] = {
    "time_now": lambda calls: (
        _nonempty(_require(calls[0], ("local_standard_time",)), "local_standard_time")
    ),
    "city_resolution": lambda calls: (
        _nonempty(_require(calls[0], ("candidates",)), "city candidates")
        + [
            failure
            for candidate in _require(calls[0], ("candidates",))
            for field in ("name", "region", "country", "level", "longitude", "latitude")
            for failure in _nonempty(candidate.get(field), f"city candidate.{field}")
        ]
    ),
    "calibration": lambda calls: (
        _nonempty(_require(calls[0], ("candidates",)), "candidates")
    ),
    "bazi_yongshen": lambda calls: (
        _nonempty(_require(calls[0], ("selected_yongshen", "yong")), "selected_yong")
        + (
            ["unsupported yongshen status"]
            if _require(calls[0], ("status",)) not in {"resolved", "partial"}
            else []
        )
    ),
    "bazi_unresolved": lambda calls: (
        (
            ["expected unresolved yongshen"]
            if _require(calls[0], ("status",)) != "unresolved"
            else []
        )
        + _nonempty(_require(calls[0], ("conflicts",)), "yongshen conflicts")
    ),
    "bazi_career": lambda calls: _assertions_are_consistent(calls[0]),
    "annual_career": lambda calls: (
        [
            f"expected one year, got {len(_require(calls[0], ('years',)))}"
        ]
        if len(_require(calls[0], ("years",))) != 1
        else _assertions_are_consistent(
            {
                "bazi": _require(calls[0], ("years",))[0]["bazi"],
                "ziwei": _require(calls[0], ("years",))[0]["ziwei"],
            }
        )
    ),
    "natal_report_pack": lambda calls: _report_pack_is_consistent(calls[0]),
    "chart_fact": lambda calls: (
        _nonempty(_require(calls[0], ("bazi", "pillars")), "bazi.pillars")
        + (
            ["ziwei must expose twelve palaces"]
            if len(_require(calls[0], ("ziwei", "shi_er_gong"))) != 12
            else []
        )
    ),
    "character_fact": lambda calls: (
        _nonempty(_require(calls[0], ("character",)), "character")
    ),
    "name_composition": lambda calls: (
        _nonempty(_require(calls[0], ("names",)), "composed names")
    ),
    "day_flow": lambda calls: (
        (
            ["wrong flow scope"]
            if _require(calls[0], ("scope",)) != "liu_ri"
            else []
        )
        + (
            ["expected one flow period"]
            if len(_require(calls[0], ("periods",))) != 1
            else []
        )
    ),
    "compatibility": lambda calls: (
        _nonempty(_require(calls[0], ("bazi", "ri_zhu")), "bazi.ri_zhu")
        + _nonempty(_require(calls[0], ("ziwei", "fu_qi_gong")), "ziwei.fu_qi_gong")
    ),
    "surname_discovery": lambda calls: (
        _nonempty(_require(calls[0], ("candidates",)), "surname candidates")
    ),
    "naming_workflow": lambda calls: (
        _nonempty(_require(calls[0], ("pools",)), "name pools")
        + _nonempty(_require(calls[1], ("evaluations",)), "name evaluations")
    ),
    "naming_validation": lambda calls: (
        _nonempty(_require(calls[1], ("evaluations",)), "name evaluations")
        + _nonempty(_require(calls[1], ("evaluations",))[0].get("errors"), "name errors")
    ),
    "liuyao_reading": lambda calls: (
        _nonempty(_require(calls[0], ("event",)), "liuyao event")
        + _nonempty(_require(calls[1], ("evidence",)), "liuyao evidence")
        + [
            failure
            for evidence in _require(calls[1], ("evidence",))
            for field in ("source_kind", "source_ref")
            for failure in _nonempty(evidence.get(field), f"liuyao evidence.{field}")
        ]
        + _nonempty(_require(calls[1], ("interpretation",)), "liuyao interpretation")
    ),
    "qimen_decision": lambda calls: (
        _nonempty(_require(calls[0], ("evidence",)), "qimen evidence")
        + _nonempty(_require(calls[0], ("interpretation",)), "qimen interpretation")
        + _nonempty(_require(calls[0], ("safety_advisory",)), "qimen safety")
        + [
            failure
            for candidate in _require(calls[0], ("timing_candidates",))
            for failure in _nonempty(candidate.get("dates"), "qimen timing dates")
            for date in candidate["dates"]
            for field in ("trigger_date", "zhi", "match")
            for failure in _nonempty(date.get(field), f"qimen timing date.{field}")
        ]
    ),
    "qimen_missing_person": lambda calls: (
        _nonempty(_require(calls[0], ("special_assertions",)), "qimen special assertions")
        + [
            "empty assertion evidence source_ref"
            for evidence in _require(calls[0], ("evidence",))
            if not evidence.get("source_ref") or not evidence.get("source_kind")
        ]
        + (
            ["duplicate qimen included domains"]
            if len(_require(calls[0], ("scope", "included_domains")))
            != len(set(_require(calls[0], ("scope", "included_domains"))))
            else []
        )
    ),
    "qimen_adverse_judgment": lambda calls: (
        _nonempty(_require(calls[0], ("judgment_assertions",)), "qimen judgments")
        + _nonempty(
            _require(calls[0], ("judgment_assertions",))[0].get("forbidden"),
            "qimen judgment forbidden statements",
        )
    ),
    "huangli_date": lambda calls: (
        [
            f"expected two days, got {len(_require(calls[0], ('days',)))}"
        ]
        if len(_require(calls[0], ("days",))) != 2
        else _nonempty(
            _require(calls[0], ("days",))[0].get("yi_ji"),
            "huangli yi_ji",
        )
    ),
    "fengshui_bazhai": lambda calls: (
        _nonempty(_require(calls[0], ("data", "ming_gua")), "ming_gua")
    ),
    "fengshui_xuankong": lambda calls: (
        _nonempty(_require(calls[0], ("data", "yun")), "xuankong yun")
    ),
}


SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "name": "time_now",
        "task": "read canonical standard time",
        "steps": [{"tool": "time_now", "arguments": {"timezone": "Asia/Shanghai"}}],
    },
    {
        "name": "city_resolution",
        "task": "resolve an ambiguous place and wait for user confirmation",
        "steps": [{"tool": "city_info", "arguments": {"city": "长沙县"}}],
    },
    {
        "name": "calibration",
        "task": "resolve an uncertain birth time",
        "steps": [
            {
                "tool": "subject_candidates",
                "arguments": {
                    "calendar_kind": "solar",
                    "recorded_date": "1990-05-20",
                    "recorded_time": "11:49",
                    "record_timezone": "Asia/Shanghai",
                    "longitude": 116.4,
                    "subject_gender": "male",
                },
            }
        ],
    },
    {
        "name": "bazi_yongshen",
        "task": "resolve the useful god",
        "steps": [{"tool": "bazi_yongshen", "arguments": {"subject": _SUBJECT}}],
    },
    {
        "name": "bazi_career",
        "task": "natal career reading",
        "steps": [
            {
                "tool": "natal_query",
                "arguments": {"subject": _SUBJECT, "life_topics": ["career"]},
            }
        ],
    },
    {
        "name": "annual_career",
        "task": "annual career reading",
        "steps": [
            {
                "tool": "natal_liunian_query",
                "arguments": {
                    "subject": _SUBJECT,
                    "window": {
                        "scope": "liu_nian",
                        "start": {"date": "2026-01-01", "timezone": "Asia/Shanghai"},
                        "count": 1,
                    },
                    "life_topics": ["career"],
                },
            }
        ],
    },
    {
        "name": "natal_report_pack",
        "task": "aggregate chart, useful god, assertions, and evidence index",
        "steps": [
            {
                "tool": "natal_report_pack",
                "arguments": {
                    "subject": _SUBJECT,
                    "window": {
                        "scope": "liu_nian",
                        "start": {"date": "2026-01-01", "timezone": "Asia/Shanghai"},
                        "count": 1,
                    },
                    "life_topics": ["career", "wealth"],
                },
            }
        ],
    },
    {
        "name": "chart_fact",
        "task": "complete chart facts",
        "steps": [{"tool": "natal_chart", "arguments": {"subject": _SUBJECT}}],
    },
    {
        "name": "day_flow",
        "task": "daily flow facts",
        "steps": [
            {
                "tool": "natal_liupan",
                "arguments": {
                    "subject": _SUBJECT,
                    "window": {
                        "scope": "liu_ri",
                        "start": _EVENT_CONTEXT,
                        "count": 1,
                        "longitude": 116.4,
                    },
                },
            }
        ],
    },
    {
        "name": "compatibility",
        "task": "cross-chart compatibility facts",
        "steps": [
            {
                "tool": "natal_bond",
                "arguments": {"subjects": {"a": _SUBJECT, "b": _SECOND_SUBJECT}},
            }
        ],
    },
    {
        "name": "surname_discovery",
        "task": "discover surname candidates",
        "steps": [{"tool": "naming_surname", "arguments": {"source_surname": "zhang"}}],
    },
    {
        "name": "naming_workflow",
        "task": "pick characters and evaluate a name",
        "steps": [
            {"tool": "naming_pick", "arguments": "USE_PREVIOUS_BAZI_YONGSHEN"},
            {
                "tool": "naming_check",
                "arguments": "USE_PREVIOUS_NAMING_PICK",
            },
        ],
    },
    {
        "name": "naming_validation",
        "task": "reject a forbidden character in a candidate name",
        "steps": [
            {"tool": "bazi_yongshen", "arguments": {"subject": _SUBJECT}},
            {"tool": "naming_check", "arguments": "USE_FORBIDDEN_NAMING_CHECK"},
        ],
    },
    {
        "name": "bazi_unresolved",
        "task": "surface an unresolved useful-god case without inventing a choice",
        "steps": [
            {"tool": "bazi_yongshen", "arguments": {"subject": _UNRESOLVED_SUBJECT}}
        ],
    },
    {
        "name": "character_fact",
        "task": "lookup one naming character",
        "steps": [{"tool": "naming_character", "arguments": {"char": "伟"}}],
    },
    {
        "name": "name_composition",
        "task": "compose candidate names",
        "steps": [
            {
                "tool": "naming_compose",
                "arguments": {
                    "first_chars": ["伟", "轩"],
                    "second_chars": ["然", "宇"],
                    "max_names": 10,
                },
            }
        ],
    },
    {
        "name": "liuyao_reading",
        "task": "cast and read a LiuYao event",
        "steps": [
            {
                "tool": "liuyao_qigua",
                "arguments": {
                    "origin": {
                        "fang_shi": "coins",
                        "tong_qian_ji_lu": [
                            ["正", "正", "反"],
                            ["正", "反", "反"],
                            ["反", "反", "反"],
                            ["正", "正", "正"],
                            ["正", "反", "反"],
                            ["正", "正", "反"],
                        ],
                    },
                    "context": {"start": _EVENT_CONTEXT, "longitude": 116.4},
                    "focus": {"kind": "matter", "matter": "career"},
                },
            },
            {"tool": "liuyao_ask", "arguments": "USE_PREVIOUS_LIUYAO_EVENT"},
        ],
    },
    {
        "name": "qimen_decision",
        "task": "QiMen timing decision",
        "steps": [
            {
                "tool": "qimen_ask",
                "arguments": {
                    "question": "近期推进合作谈判的时机如何？",
                    "context": {"start": _EVENT_CONTEXT, "longitude": 116.4},
                    "method": {
                        "scope": "hour",
                        "school": "zhuanpan",
                        "dingju_method": "chaibu",
                    },
                    "focus": {"kind": "matter", "matter": "career"},
                },
            }
        ],
    },
    {
        "name": "qimen_missing_person",
        "task": "specialized missing-person direction assertion",
        "steps": [
            {
                "tool": "qimen_ask",
                "arguments": {
                    "question": "近期寻找失踪亲属的线索如何？",
                    "context": {"start": _EVENT_CONTEXT, "longitude": 116.4},
                    "method": {
                        "scope": "hour",
                        "school": "zhuanpan",
                        "dingju_method": "chaibu",
                    },
                    "focus": {"kind": "matter", "matter": "missing_person"},
                    "rule": "missing_person",
                },
            }
        ],
    },
    {
        "name": "qimen_adverse_judgment",
        "task": "surface an adverse judgment candidate without softening it",
        "steps": [
            {
                "tool": "qimen_ask",
                "arguments": {
                    "question": "近期推进合作谈判的时机如何？",
                    "context": {"start": _QIMEN_ADVERSE_CONTEXT, "longitude": 116.4},
                    "method": {
                        "scope": "hour",
                        "school": "zhuanpan",
                        "dingju_method": "chaibu",
                    },
                    "focus": {"kind": "matter", "matter": "career"},
                },
            }
        ],
    },
    {
        "name": "huangli_date",
        "task": "two-day almanac suitability",
        "steps": [
            {
                "tool": "huangli_ask",
                "arguments": {
                    "event": "travel",
                    "window": {"scope": "liu_ri", "start": _DATE_CONTEXT, "count": 2},
                },
            }
        ],
    },
    {
        "name": "fengshui_bazhai",
        "task": "Bazhai life-gua facts",
        "steps": [
            {"tool": "fengshui_ask", "arguments": {"mode": "bazhai_chart", "subject": _SUBJECT}},
        ],
    },
    {
        "name": "fengshui_xuankong",
        "task": "XuanKong chart facts",
        "steps": [
            {
                "tool": "fengshui_ask",
                "arguments": {
                    "mode": "xuankong_chart",
                    "zuo_shan": 0,
                    "xiang_shan": 12,
                    "start": _EVENT_CONTEXT,
                },
            }
        ],
    },
)


def _wire_size(value: Any) -> int:
    return len(canonical_json(value).encode("utf-8"))


def _tool_metrics(tool: Any) -> dict[str, Any]:
    raw = tool.model_dump_json(by_alias=True, exclude_none=True)
    document = tool.model_dump(by_alias=True, exclude_none=True, mode="json")
    input_schema = document.get("inputSchema")
    output_schema = document.get("outputSchema")
    return {
        "name": tool.name,
        "wire_bytes": len(raw.encode("utf-8")),
        "wire_chars": len(raw),
        "estimated_tokens": estimate_tokens(raw),
        "input_schema_bytes": _wire_size(input_schema),
        "output_schema_bytes": _wire_size(output_schema),
        "schema_tokens": estimate_tokens(input_schema) + estimate_tokens(output_schema),
    }


def _call_metrics(
    *,
    scenario: str,
    index: int,
    tool: str,
    arguments: Any,
    input_schema: dict[str, Any],
    output_schema: dict[str, Any],
    started: float,
    result: Any,
) -> dict[str, Any]:
    structured = result.structured_content
    text_parts = [content.text for content in result.content if content.type == "text"]
    text_matches = False
    text_json_error = None
    if text_parts:
        try:
            text_matches = json.loads(text_parts[0]) == structured
        except json.JSONDecodeError as exc:
            text_json_error = str(exc)
    input_errors = schema_errors(input_schema, arguments)
    output_errors = schema_errors(output_schema, structured) if not result.is_error else []
    result_wire = {
        "structuredContent": structured,
        "content": [content.model_dump(by_alias=True, exclude_none=True) for content in result.content],
    }
    text_bytes = sum(len(content.text.encode("utf-8")) for content in result.content)
    structured_bytes = _wire_size(structured)
    return {
        "scenario": scenario,
        "call_index": index,
        "tool": tool,
        "ok": not result.is_error,
        "duration_seconds": round(time.perf_counter() - started, 6),
        "input_schema_ok": not input_errors,
        "output_schema_ok": not output_errors,
        "schema_errors": input_errors + output_errors,
        "text_content_count": len(result.content),
        "text_matches_structured": text_matches,
        "text_json_error": text_json_error,
        "arguments_bytes": _wire_size(arguments),
        "structured_bytes": structured_bytes,
        "text_bytes": text_bytes,
        "result_wire_bytes": _wire_size(result_wire),
        "estimated_tokens": {
            "arguments": estimate_tokens(arguments),
            "input_schema": estimate_tokens(input_schema),
            "output_schema": estimate_tokens(output_schema),
            "structured_result": estimate_tokens(structured),
            "text_result": estimate_tokens(text_parts[0] if text_parts else ""),
            "text_json_error": text_json_error,
            "result_total": estimate_tokens(structured)
            + sum(estimate_tokens(text) for text in text_parts),
            "task_total": estimate_tokens(arguments)
            + estimate_tokens(input_schema)
            + estimate_tokens(output_schema)
            + estimate_tokens(structured)
            + sum(estimate_tokens(text) for text in text_parts),
        },
        "started_at_monotonic": started,
        "structured_content": structured,
    }


async def _run() -> dict[str, Any]:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=_DEFAULT_URL)
    parser.add_argument("--output", help="write the full JSON report to this path")
    parser.add_argument("--fail-on-quality", action="store_true")
    args = parser.parse_args()

    started_at = time.perf_counter()
    failures: list[str] = []
    async with Client(args.url) as client:
        tools = await client.list_tools()
        if len(tools.tools) != 20:
            failures.append(f"expected 20 tools, got {len(tools.tools)}")
        tool_metrics = [_tool_metrics(tool) for tool in tools.tools]
        schemas = {
            tool.name: tool.model_dump(by_alias=True, exclude_none=True, mode="json")
            for tool in tools.tools
        }
        tools_wire = {
            "tools": [document for document in schemas.values()],
        }
        tools_report = {
            "tool_count": len(schemas),
            "wire_bytes": _wire_size(tools_wire),
            "estimated_tokens": estimate_tokens(tools_wire),
            "tools": tool_metrics,
        }

        previous: dict[str, Any] = {}
        scenario_reports: list[dict[str, Any]] = []
        for scenario in SCENARIOS:
            scenario_name = scenario["name"]
            calls: list[dict[str, Any]] = []
            call_reports: list[dict[str, Any]] = []
            scenario_started = time.perf_counter()
            try:
                for index, step in enumerate(scenario["steps"]):
                    tool = step["tool"]
                    arguments = step["arguments"]
                    if arguments == "USE_PREVIOUS_BAZI_YONGSHEN":
                        arguments = {
                            "selected_yongshen": previous["bazi_yongshen"]
                        }
                    elif arguments == "USE_PREVIOUS_NAMING_PICK":
                        arguments = {
                            "given_names": ["伟轩"],
                            "selected_yongshen": previous["bazi_yongshen"],
                            "forbidden_chars": [],
                            "required_chars": [],
                        }
                    elif arguments == "USE_FORBIDDEN_NAMING_CHECK":
                        arguments = {
                            "given_names": ["伟轩"],
                            "selected_yongshen": previous["bazi_yongshen"],
                            "forbidden_chars": ["伟"],
                            "required_chars": [],
                        }
                    elif arguments == "USE_PREVIOUS_LIUYAO_EVENT":
                        arguments = {"event": previous["liuyao_qigua"]["event"]}

                    started = time.perf_counter()
                    result = await client.call_tool(tool, arguments)
                    call_reports.append(
                        _call_metrics(
                            scenario=scenario_name,
                            index=index,
                            tool=tool,
                            arguments=arguments,
                            input_schema=schemas[tool]["inputSchema"],
                            output_schema=schemas[tool].get("outputSchema", {}),
                            started=started,
                            result=result,
                        )
                    )
                    if result.is_error:
                        raise ValueError(
                            result.content[0].text if result.content else "tool error"
                        )
                    calls.append(result.structured_content)
                    if tool == "bazi_yongshen":
                        previous["bazi_yongshen"] = calls[-1]
                    elif tool == "naming_pick":
                        previous["naming_pick"] = calls[-1]
                    elif tool == "liuyao_qigua":
                        previous["liuyao_qigua"] = calls[-1]
                quality_failures = TASK_QUALITY[scenario_name](calls)
            except Exception as exc:
                quality_failures = [f"{type(exc).__name__}: {exc}"]
            report = {
                "scenario": scenario_name,
                "task": scenario["task"],
                "ok": not quality_failures,
                "quality_failures": quality_failures,
                "call_count": len(call_reports),
                "duration_seconds": round(time.perf_counter() - scenario_started, 6),
                "calls": call_reports,
            }
            report["estimated_tokens"] = {
                "task_total": sum(
                    call["estimated_tokens"]["task_total"]
                    for call in call_reports
                ),
                "structured_result": sum(
                    call["estimated_tokens"]["structured_result"]
                    for call in call_reports
                ),
                "text_result": sum(
                    call["estimated_tokens"]["text_result"]
                    for call in call_reports
                ),
            }
            report["wire_bytes"] = {
                "arguments": sum(call["arguments_bytes"] for call in call_reports),
                "structured_result": sum(
                    call["structured_bytes"] for call in call_reports
                ),
                "text_result": sum(call["text_bytes"] for call in call_reports),
            }
            if not report["ok"]:
                failures.append(f"{scenario_name}: {'; '.join(quality_failures)}")
            scenario_reports.append(report)

    duration = time.perf_counter() - started_at
    all_calls = [call for scenario in scenario_reports for call in scenario["calls"]]
    report = {
        "kind": "liki-mcp-surface-benchmark",
        "url": args.url,
        "ok": not failures,
        "failures": failures,
        "duration_seconds": round(duration, 6),
        "token_estimator": {
            "kind": "deterministic_heuristic",
            "rules": "CJK=1 token; other text≈4 chars/token",
        },
        "tools_list": tools_report,
        "scenarios": scenario_reports,
        "summary": {
            "scenario_count": len(scenario_reports),
            "call_count": len(all_calls),
            "scenario_ok_count": sum(item["ok"] for item in scenario_reports),
            "schema_error_count": sum(
                len(call["schema_errors"]) for call in all_calls
            ),
            "text_mismatch_count": sum(
                not call["text_matches_structured"] for call in all_calls
            ),
            "wire_bytes": {
                "tools_list": tools_report["wire_bytes"],
                "arguments": sum(item["wire_bytes"]["arguments"] for item in scenario_reports),
                "structured_result": sum(
                    item["wire_bytes"]["structured_result"] for item in scenario_reports
                ),
                "text_result": sum(item["wire_bytes"]["text_result"] for item in scenario_reports),
            },
            "estimated_tokens": {
                "tools_list": tools_report["estimated_tokens"],
                "all_scenarios": sum(
                    item["estimated_tokens"]["task_total"] for item in scenario_reports
                ),
                "average_scenario": (
                    round(
                        statistics.mean(
                            item["estimated_tokens"]["task_total"]
                            for item in scenario_reports
                        ),
                        1,
                    )
                    if scenario_reports
                    else 0
                ),
                "max_scenario": max(
                    (item["estimated_tokens"]["task_total"] for item in scenario_reports),
                    default=0,
                ),
            },
        },
    }
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
    print(
        json.dumps(
            {
                "ok": report["ok"],
                "tools_list_bytes": tools_report["wire_bytes"],
                "tools_list_tokens": tools_report["estimated_tokens"],
                "scenario_count": report["summary"]["scenario_count"],
                "scenario_ok_count": report["summary"]["scenario_ok_count"],
                "all_scenario_tokens": report["summary"]["estimated_tokens"][
                    "all_scenarios"
                ],
                "failures": failures,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if failures or args.fail_on_quality:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(_run())
