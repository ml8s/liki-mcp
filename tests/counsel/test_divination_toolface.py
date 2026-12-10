"""Divination tool-face contract tests."""

import pytest
from pydantic import BaseModel, ValidationError

from counsel.contracts.divination import LiuyaoAskInput, QimenAskInput


def _liuyao_event(*, yong_shen="世爻"):
    qi_gua = {
        "qi_gua_ji_lu": {
            "fang_shi": "yaos", "yao_xu": "bottom_up",
            "yao_zhi": [7, 7, 7, 7, 7, 7], "dong_yao": [],
        },
        "qi_gua_qing_jing": {
            "shi_jian": "2026-10-01T10:00:00+08:00",
            "jing_du": 116.4,
        },
    }
    qi_gua["qi_gua_qing_jing"]["qu_yong"] = yong_shen
    return qi_gua


def _rejects(model: type[BaseModel], instance: dict) -> None:
    with pytest.raises(ValidationError):
        model.model_validate(instance)


def _accepts(model: type[BaseModel], instance: dict) -> None:
    model.model_validate(instance)


def test_liuyao_ask_input_rejects_ambiguous_sources_and_modes():
    base = {"event": _liuyao_event()}
    auto_qigua = dict(base["event"])
    auto_qigua["qi_gua_ji_lu"] = {"fang_shi": "auto"}
    _rejects(LiuyaoAskInput, {**base, "qi_gua_ji_lu": base["event"]["qi_gua_ji_lu"]})
    _rejects(LiuyaoAskInput, {"event": auto_qigua})
    _rejects(LiuyaoAskInput, {**base, "perspective": "male"})
    _accepts(LiuyaoAskInput, base)


def test_liuyao_ask_input_rejects_topic_field():
    base = {"event": _liuyao_event()}
    _rejects(LiuyaoAskInput, {**base, "topic": "career"})
    assert "topic" not in LiuyaoAskInput.model_json_schema()["properties"]


def test_qimen_ask_input_rejects_invalid_event_and_focus():
    hour = {"scope": "hour", "school": "zhuanpan", "dingju_method": "chaibu"}
    _rejects(QimenAskInput, {
        "question": "该往哪里推进？",
        "context": {
            "start": {
                "date": "2026-10-01", "time": "10:00", "timezone": "Asia/Shanghai"
            },
            "longitude": 121.47,
        },
        "method": hour,
    })
    _rejects(QimenAskInput, {
        "question": "该往哪里推进？",
        "context": {
            "start": {
                "date": "2026-10-01", "time": "10:00", "timezone": "Asia/Shanghai"
            },
            "longitude": 121.47,
        },
        "method": hour,
        "focus": {"kind": "matter", "matter": "wealth", "yong_shen": ["生门"]},
    })
    _rejects(QimenAskInput, {
        "question": "该往哪里推进？",
        "context": {
            "start": {
                "date": "2026-10-01", "time": "10:00", "timezone": "Asia/Shanghai"
            },
            "longitude": 121.47,
        },
        "method": {
            "scope": "hour", "school": "zhuanpan", "dingju_method": "chaibu",
        },
        "focus": {"kind": "matter", "matter": "wealth"},
        "quarter_rule": "ten_minute_sanyuan",
    })
    _accepts(QimenAskInput, {
        "question": "该往哪里推进？",
        "context": {
            "start": {
                "date": "2026-10-01", "time": "10:00", "timezone": "Asia/Shanghai"
            },
            "longitude": 121.47,
        },
        "method": hour,
        "focus": {"kind": "matter", "matter": "wealth"},
    })


def test_qimen_ask_method_schema_rejects_incompatible_forms():
    event = {
        "question": "该往哪里推进？",
        "context": {
            "start": {
                "date": "2026-10-01", "time": "10:00", "timezone": "Asia/Shanghai"
            },
            "longitude": 121.47,
        },
    }

    _rejects(QimenAskInput, {
        **event,
        "method": {"scope": "hour", "school": "jinhan_yujing"},
        "rule": "lost_property",
    })
    _rejects(QimenAskInput, {
        **event,
        "method": {"scope": "day", "school": "mingfa_feipan", "dingju_method": "chaibu"},
    })
    _rejects(QimenAskInput, {
        **event,
        "method": {
            "scope": "quarter", "school": "mingfa_feipan",
            "quarter_rule": "ten_minute_sanyuan",
        },
    })
    _rejects(QimenAskInput, {
        **event,
        "method": {
            "scope": "quarter", "school": "zhuanpan",
            "quarter_rule": "ten_minute_sanyuan", "base_dingju_method": "chaibu",
        },
    })
    _rejects(QimenAskInput, {
        **event,
        "method": {"scope": "month", "school": "zhuanpan", "dingju_method": "chaibu"},
    })
    _rejects(QimenAskInput, {
        **event,
        "method": {"scope": "hour", "school": "zhuanpan", "dingju_method": "bad"},
    })

    _accepts(QimenAskInput, {
        **event,
        "method": {
            "scope": "quarter", "school": "zhuanpan",
            "quarter_rule": "twelve_minute_ten_division",
            "base_dingju_method": "chaibu",
            "dun_source": "hour_branch",
            "hour_boundary": "late_zi",
        },
    })
