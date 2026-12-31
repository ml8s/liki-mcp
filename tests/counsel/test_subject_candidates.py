"""The birth-time resolver must remain MingliGo-aligned by name and contract."""


import pytest
from jsonschema import Draft202012Validator

from counsel.contracts import COUNSEL_TOOLS
from counsel.natal.tools.subject_candidates import subject_candidates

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
            "reasons": [{"reason_kind": "input", "explanation": "输入时间"}],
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
        "recorded_shichen": "午",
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


def test_subject_candidates_proxy_uses_the_same_mingligo_method(monkeypatch):
    calls = []

    def fake_call(method, params, *args, **kwargs):
        calls.append((method, params))
        assert method == "subject_candidates"
        return {"data": UPSTREAM}

    monkeypatch.setattr("counsel.mingligo_client.call", fake_call)
    assert subject_candidates(**INPUT) == UPSTREAM
    assert calls == [("subject_candidates", INPUT)]


@pytest.mark.parametrize("arguments", BRANCHES)
def test_subject_candidates_accepts_every_documented_branch(monkeypatch, arguments):
    calls = []

    def fake_call(method, params, *args, **kwargs):
        calls.append(params)
        return {"data": UPSTREAM}

    monkeypatch.setattr("counsel.mingligo_client.call", fake_call)
    assert subject_candidates(**arguments) == UPSTREAM
    assert calls == [arguments]


def test_subject_candidates_normalizes_documented_shichen_alias(monkeypatch):
    calls = []

    def fake_call(method, params, *args, **kwargs):
        calls.append(params)
        return {"data": UPSTREAM}

    monkeypatch.setattr("counsel.mingligo_client.call", fake_call)
    arguments = {
        "calendar_kind": "solar",
        "recorded_date": "1990-05-20",
        "recorded_shichen": "午时",
        "record_timezone": "Asia/Shanghai",
        "longitude": 116.4,
        "subject_gender": "male",
    }
    assert subject_candidates(**arguments) == UPSTREAM
    assert calls == [{**arguments, "recorded_shichen": "午"}]


def test_subject_candidates_rejects_schema_valid_but_branch_invalid_input(monkeypatch):
    def fake_call(*args, **kwargs):
        raise AssertionError("invalid input must fail before the upstream call")

    monkeypatch.setattr("counsel.mingligo_client.call", fake_call)
    arguments = {
        "calendar_kind": "solar",
        "record_timezone": "Asia/Shanghai",
        "longitude": 116.4,
        "subject_gender": "male",
    }
    contract = next(item for item in COUNSEL_TOOLS if item.name == "subject_candidates")
    errors = list(Draft202012Validator(contract.input_schema).iter_errors(arguments))
    assert errors


def test_subject_candidates_schema_documents_all_branches():
    contract = next(item for item in COUNSEL_TOOLS if item.name == "subject_candidates")
    branches = contract.input_schema["oneOf"]
    assert len(branches) == len(BRANCHES)
    assert all(branch.get("description") for branch in branches)
    for branch in branches:
        properties = branch["properties"]
        for name in branch["required"]:
            assert properties[name].get("description"), name
