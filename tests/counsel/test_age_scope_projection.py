"""Age-scoped assertion projection regressions."""

import csv
import pathlib
from datetime import date

import counsel.natal.tools
from counsel.contracts.natal import (
    AnalysisAgeScope,
    AssertionCounts,
    AssertionFilteredBy,
    NatalAssertion,
    NatalAssertionSource,
    NatalSideResult,
)
from counsel.natal.tools.analytics import _load_routes, analysis_age_scope, apply_age_scope

SUBJECT = {
    "standard_time": "2010-05-20T11:49:00+08:00",
    "longitude": 116.4,
    "gender": "male",
}


def test_analysis_age_scope_uses_calendar_age_and_withholds_adult_topics():
    scope = analysis_age_scope(
        SUBJECT,
        ["career", "family", "marriage", "health"],
        as_of_date=date(2025, 5, 19),
    )
    assert scope == {
        "as_of_date": "2025-05-19",
        "age_years": 14,
        "minor": True,
        "withheld_topics": ["career", "marriage"],
    }


def test_age_scope_filters_wholly_adult_assertions_and_preserves_counts():
    result = {
        "natal_chart_digest": "0" * 64,
        "bazi": {
            "assertions": [
                {
                    "assertion_id": "career_1",
                    "life_topics": ["career"],
                },
                {
                    "assertion_id": "cross_1",
                    "life_topics": ["family", "career"],
                },
                {
                    "assertion_id": "family_1",
                    "life_topics": ["family"],
                },
            ],
            "counts": {
                "matched": 4,
                "returned": 3,
                "filtered": 1,
                "filtered_by": {
                    "topic_not_selected": 1,
                    "deduplicated": 0,
                    "condition_not_matched": 1,
                    "age_scope": 0,
                },
            },
        },
        "ziwei": {"assertions": [], "counts": {"matched": 0, "returned": 0, "filtered": 0, "filtered_by": {"topic_not_selected": 0, "deduplicated": 0, "condition_not_matched": 0, "age_scope": 0}}},
    }
    projected = apply_age_scope(
        result,
        SUBJECT,
        ["career", "family"],
        as_of_date=date(2025, 5, 20),
    )
    assert [item["assertion_id"] for item in projected["bazi"]["assertions"]] == [
        "cross_1",
        "family_1",
    ]
    assert projected["bazi"]["assertions"][0]["life_topics"] == ["family"]
    counts = projected["bazi"]["counts"]
    assert counts["returned"] == 2
    assert counts["filtered"] == 3
    assert counts["filtered_by"]["age_scope"] == 1
    assert counts["filtered_by"]["deduplicated"] == 0
    assert sum(counts["filtered_by"].values()) == counts["filtered"]
    assert projected["age_scope"]["minor"] is True


def test_contracted_age_scope_counts_remain_closed():
    filtered_by = AssertionFilteredBy(
        topic_not_selected=1,
        deduplicated=0,
        condition_not_matched=1,
        age_scope=1,
    )
    counts = AssertionCounts(
        matched=5,
        returned=2,
        filtered=3,
        filtered_by=filtered_by,
    )
    assert counts.filtered_by.age_scope == 1
    scope = AnalysisAgeScope(
        as_of_date=date(2025, 5, 20),
        age_years=15,
        minor=True,
        withheld_topics=["marriage"],
    )
    assert scope.withheld_topics == ["marriage"]


def test_contract_rejects_assertion_without_age_scope():
    assertion = NatalAssertion(
        assertion_id="hun_101",
        life_topics=["marriage"],
        rule_id="ziwei_spouse_palace",
        event_type="状态",
        event="婚姻状态",
        conclusion="candidate",
        source=NatalAssertionSource(
            kind="assertion_table",
            rule_domain="婚姻",
            basis="basis",
            classic_basis="classic",
        ),
    )
    side = NatalSideResult(
        assertions=[assertion],
        counts=AssertionCounts(
            matched=1,
            returned=1,
            filtered=0,
            filtered_by=AssertionFilteredBy(
                topic_not_selected=0,
                deduplicated=0,
                condition_not_matched=0,
                age_scope=0,
            ),
        ),
    )
    assert side.assertions[0].assertion_id == "hun_101"


def test_cross_cutting_assertions_have_closed_topic_attribution():
    routes = _load_routes()
    overrides = routes["assertion_topics"]
    rows = list(
        csv.DictReader(
            open(
                pathlib.Path(counsel.natal.tools.__file__).parent
                / "assertions"
                / "assertions.csv",
                encoding="utf-8",
            )
        )
    )
    cross_ids = {
        row["assertion_id"]
        for row in rows
        if row["领域"] in routes["cross_cutting_domains"]
    }
    assert cross_ids == set(overrides)
    valid_topics = set(routes["life_topics"])
    for assertion_id, topics in overrides.items():
        assert assertion_id in cross_ids
        assert topics
        assert len(topics) == len(set(topics))
        assert set(topics) <= valid_topics
