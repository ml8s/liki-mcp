"""Canonical-chart factor consistency across counsel and direct evaluation."""

import pytest

SAMPLES = [
    ("1990-05-20T03:49:00Z", "Asia/Shanghai", "male", 116.4),
    ("1985-11-03T00:15:00Z", "Asia/Shanghai", "female", 104.07),
    ("1999-12-31T16:30:00Z", "Asia/Shanghai", "male", 121.47),
]



def _subject(instant: str, timezone: str, gender: str, longitude: float) -> dict:
    from tests.time_helpers import standard_time_from_instant
    return {
        "standard_time": standard_time_from_instant(instant, timezone),
        "longitude": longitude,
        "gender": gender,
    }


def _full_pan(instant, timezone, gender, longitude):
    from counsel.natal.tools.natal_judgment import _build_natal_chart
    return _build_natal_chart(_subject(instant, timezone, gender, longitude))


def _diff_fields(a: dict, b: dict) -> tuple[list[str], list[str]]:
    return [k for k in a if a.get(k) != b.get(k)], [k for k in a if k not in b]


@pytest.mark.parametrize("sample", SAMPLES)
def test_internal_factor_snapshot_matches_direct_evaluation(sample):
    from counsel.natal.tools.factors import evaluate_factors
    from counsel.natal.tools.natal_judgment import _factor_snapshots

    instant, timezone, gender, longitude = sample
    subject = _subject(instant, timezone, gender, longitude)
    natal_chart = _full_pan(instant, timezone, gender, longitude)
    for technique, shushi in (("bazi", "bazi"), ("ziwei", "ziwei")):
        direct = evaluate_factors(gender, natal_chart, shushi=shushi)
        remote = _factor_snapshots(subject)[technique]["facts"]
        diff, missing = _diff_fields(direct, remote)
        assert not diff and not missing, (
            f"{technique} factors differ: diff={diff[:5]} missing={missing[:5]}"
        )


@pytest.mark.parametrize("sample", SAMPLES)
def test_liunian_range_is_deterministic(sample):
    from counsel.natal.tools.charts import _bazi_liunian_range, _ziwei_liunian_range
    from counsel.natal.tools.factors import evaluate_liunian_snap_from_natal_chart

    instant, timezone, gender, longitude = sample
    subject = _subject(instant, timezone, gender, longitude)
    natal_chart = _full_pan(instant, timezone, gender, longitude)
    first = evaluate_liunian_snap_from_natal_chart(
        natal_chart,
        {
            "bazi": _bazi_liunian_range(subject, 2030, 1)[0],
            "ziwei": _ziwei_liunian_range(subject, 2030, 1)[0],
        },
        year=2030,
    )
    second = evaluate_liunian_snap_from_natal_chart(
        natal_chart,
        {
            "bazi": _bazi_liunian_range(subject, 2030, 1)[0],
            "ziwei": _ziwei_liunian_range(subject, 2030, 1)[0],
        },
        year=2030,
    )
    assert first == second
    assert first["_snapshot_type"] == "liunian"
