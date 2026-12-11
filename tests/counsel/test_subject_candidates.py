"""The birth-time resolver must remain MingliGo-aligned by name and contract."""

import asyncio
from typing import Any

import pytest
from mcp import Client

from counsel.contracts import COUNSEL_TOOLS
from counsel.counsel_mcp import create_counsel_root_mcp

INPUT = {
    "calendar_kind": "solar",
    "recorded_date": "1990-05-20",
    "recorded_time": "11:49",
    "record_timezone": "Asia/Shanghai",
    "longitude": 116.4,
    "subject_gender": "male",
}

UPSTREAM = {
    "candidates": [
        {
            "subject": {
                "standard_time": "1990-05-20T11:49:00+08:00",
                "longitude": 116.4,
                "gender": "male",
            },
            "reasons": [
                {
                    "reason_kind": "input",
                    "explanation": "输入时间",
                }
            ],
        }
    ]
}

BRANCHES = [
    {
        "calendar_kind": "solar",
        "recorded_date": "1990-05-20",
        "recorded_time": "11:49",
        "record_timezone": "Asia/Shanghai",
        "longitude": 116.4,
        "subject_gender": "male",
    },
    {
        "calendar_kind": "lunar",
        "recorded_lunar": {"year": 1990, "month": 4, "day": 26},
        "recorded_time": "11:49",
        "record_timezone": "Asia/Shanghai",
        "longitude": 116.4,
        "subject_gender": "male",
    },
    {
        "calendar_kind": "solar",
        "recorded_date": "1990-05-20",
        "recorded_shichen": "午时",
        "record_timezone": "Asia/Shanghai",
        "longitude": 116.4,
        "subject_gender": "male",
    },
    {
        "calendar_kind": "solar",
        "recorded_date": "1990-05-20",
        "recorded_time_range": {"start": "11:00", "end": "13:00"},
        "record_timezone": "Asia/Shanghai",
        "longitude": 116.4,
        "subject_gender": "male",
    },
]


def _call(server, name: str, arguments: dict[str, Any]):
    async def call():
        async with Client(server, mode="legacy") as client:
            return await client.call_tool(name, arguments)

    return asyncio.run(call())


def test_subject_candidates_proxy_uses_the_same_mingligo_method(monkeypatch):
    calls = []

    def fake_call(method, params, *args, **kwargs):
        calls.append((method, params))
        if method != "subject_candidates":
            raise AssertionError("subject_candidates must call the aligned MingliGo method")
        return {"data": UPSTREAM}

    monkeypatch.setattr("counsel.mingligo_client.call", fake_call)
    result = asyncio.run(
        create_counsel_root_mcp().call_tool("subject_candidates", INPUT)
    ).structured_content

    assert calls == [("subject_candidates", INPUT)]
    assert result == UPSTREAM
    assert result["candidates"][0]["reasons"][0]["reason_kind"] == "input"


@pytest.mark.parametrize("arguments", BRANCHES)
def test_subject_candidates_accepts_every_documented_branch(monkeypatch, arguments):
    calls = []

    def fake_call(method, params, *args, **kwargs):
        calls.append((method, params))
        return {"data": UPSTREAM}

    monkeypatch.setattr("counsel.mingligo_client.call", fake_call)
    result = _call(create_counsel_root_mcp(), "subject_candidates", arguments)

    assert calls == [("subject_candidates", arguments)]
    assert result.structured_content == UPSTREAM


def test_subject_candidates_rejects_schema_valid_but_branch_invalid_input(monkeypatch):
    def fake_call(*args, **kwargs):
        raise AssertionError("invalid input must fail before the upstream call")

    monkeypatch.setattr("counsel.mingligo_client.call", fake_call)
    result = _call(
        create_counsel_root_mcp(),
        "subject_candidates",
        {
            "calendar_kind": "solar",
            "record_timezone": "Asia/Shanghai",
            "longitude": 116.4,
            "subject_gender": "male",
        },
    )
    assert result.is_error is True
    assert (
        "invalid_arguments: input: no schema branch matched; "
        "provide exactly one documented alternative"
        in result.content[0].text
    )


def test_subject_candidates_schema_documents_all_branches():
    contract = next(item for item in COUNSEL_TOOLS if item.name == "subject_candidates")
    branches = contract.input_schema["oneOf"]
    assert len(branches) == len(BRANCHES)
    assert all(branch.get("description") for branch in branches)
    for branch in branches:
        properties = branch["properties"]
        for name in branch["required"]:
            assert properties[name].get("description"), name
