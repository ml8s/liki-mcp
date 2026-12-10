"""The birth-time resolver must remain MingliGo-aligned by name and contract."""

import asyncio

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
