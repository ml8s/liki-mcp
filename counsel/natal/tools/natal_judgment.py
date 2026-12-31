"""Counsel decision methods.

All chart-producing input is a resolved subject. Counsel may compute judgment
facts from the resulting canonical charts, but it never accepts a large chart
back from the caller as a substitute for that subject.
"""

from concurrent.futures import ThreadPoolExecutor

from counsel.domain.natal.duanyu.matching import match_rule
from counsel.natal.tools.chart_integrity import with_natal_chart_digest
from counsel.natal.tools.chart_schema import validate_natal_chart
from counsel.natal.tools.charts import _bazi_chart, _ziwei_chart
from counsel.natal.tools.factors import evaluate_factors
from counsel.natal.tools.yongshen import published_yongshen, resolve_yongshen


def _validate_subject(subject: object, action: str = "subject") -> dict:
    if not isinstance(subject, dict):
        raise ValueError(f"{action} must be an object")
    for key in ("standard_time", "longitude", "gender"):
        if key not in subject:
            raise ValueError(f"{action}.{key} is required")
    return subject


def _build_natal_chart(subject: dict) -> dict:
    subject = _validate_subject(subject)
    with ThreadPoolExecutor(max_workers=2) as executor:
        bazi_future = executor.submit(_bazi_chart, subject)
        ziwei_future = executor.submit(_ziwei_chart, subject)
        bazi = bazi_future.result()
        ziwei = ziwei_future.result()
    natal_chart = with_natal_chart_digest(
        {
            "subject": subject,
            "bazi": bazi,
            "ziwei": ziwei,
            "ziwei_daxian": ziwei.get("da_xian"),
        }
    )
    validate_natal_chart(natal_chart, action="internal factor snapshot")
    return natal_chart


def bazi_yongshen(subject: dict) -> dict:
    """Resolve subject -> Bazi chart -> unique yongshen decision."""
    subject = _validate_subject(subject, "subject")
    bazi = _bazi_chart(subject)
    if not (bazi.get("pillars") or {}).get("ri"):
        raise ValueError("bazi.chart returned an invalid Bazi chart")
    return published_yongshen(resolve_yongshen(bazi))


def _factor_snapshots_for_chart(
    natal_chart: dict,
    selected_yongshen: dict | None = None,
) -> dict[str, dict]:
    """Reuse one canonical natal chart for both technique factor snapshots."""
    gender = natal_chart["subject"]["gender"]
    if selected_yongshen is None:
        selected_yongshen = published_yongshen(resolve_yongshen(natal_chart["bazi"]))
    snapshots: dict[str, dict] = {}
    for technique, _shushi in (("bazi", "bazi"), ("ziwei", "ziwei")):
        factor_snapshot = {
            "provenance": {
                "technique": technique,
                "subject": natal_chart["subject"],
                "context": {"gender": gender},
                "natal_chart_digest": natal_chart["natal_chart_digest"],
            },
            "facts": evaluate_factors(gender, natal_chart, shushi=technique),
        }
        if technique == "bazi":
            factor_snapshot["selected_yongshen"] = {
                "selected_yongshen": selected_yongshen["selected_yongshen"],
                "status": selected_yongshen["status"],
            }
            factor_snapshot["provenance"].update(
                {
                    "policy_id": selected_yongshen["policy_id"],
                }
            )
        snapshots[technique] = factor_snapshot
    return snapshots


def _factor_snapshots(subject: dict) -> dict[str, dict]:
    """Internal subject -> canonical charts -> both technique factor snapshots."""
    natal_chart = _build_natal_chart(subject)
    return _factor_snapshots_for_chart(natal_chart)


def _natal_query_from_snapshots(
    factor_snapshots: dict[str, dict],
    life_topics: list[str],
) -> dict:
    """Factor snapshots + topics -> the same projection as natal_query."""
    from counsel.natal.tools.analytics import (
        _add_source_counts,
        _deduplicate,
        _empty_source_counts,
        _flatten_side_result,
        _gated_assertion_ids,
        _load_routes,
        _public_assertion,
        _public_counts,
        _require_life_topics,
        apply_age_scope,
    )
    from counsel.natal.tools.factor_constants import load_constants

    context = factor_snapshots["bazi"]["provenance"]["context"] or {}
    side_labels = load_constants()["命理侧"]["标签"]
    selected = _require_life_topics(life_topics)
    routes = _load_routes()
    snapshots = {
        side_labels["bazi"]: factor_snapshots["bazi"]["facts"],
        side_labels["ziwei"]: factor_snapshots["ziwei"]["facts"],
        "context": context,
    }
    grouped: dict[str, list[dict]] = {"bazi": [], "ziwei": []}
    source_counts = _empty_source_counts()
    gated_ids: dict[str, set[str]] = {"bazi": set(), "ziwei": set()}
    for _topic, route in selected:
        for rule in route["natal_rules"]:
            result = match_rule(rule, snapshots, include_gated=True)
            result["_rule"] = rule
            part, part_counts = _flatten_side_result(result, selected, routes)
            _add_source_counts(source_counts, part_counts)
            rule_gated_ids = _gated_assertion_ids({rule: result}, selected, routes)
            for technique in ("bazi", "ziwei"):
                gated_ids[technique].update(rule_gated_ids[technique])
                grouped[technique].extend(part[technique])

    side_results = {}
    for technique in ("bazi", "ziwei"):
        assertions = [
            _public_assertion(item)
            for item in _deduplicate(grouped[technique])
        ]
        side_results[technique] = {
            "assertions": assertions,
            "counts": _public_counts(
                source_counts[technique]["matched"],
                source_counts[technique]["topic_not_selected"],
                len(assertions),
                len(gated_ids[technique]),
            ),
            "gated_assertion_ids": sorted(gated_ids[technique]),
        }
    result = {
        "natal_chart_digest": factor_snapshots["bazi"]["provenance"]["natal_chart_digest"],
        **side_results,
    }
    return apply_age_scope(
        result,
        factor_snapshots["bazi"]["provenance"]["subject"],
        life_topics,
    )


def natal_query(subject: dict, life_topics: list[str]) -> dict:
    """Subject + topics -> combined Bazi and Ziwei natal assertions."""
    factor_snapshots = _factor_snapshots(subject)
    return _natal_query_from_snapshots(factor_snapshots, life_topics)


def natal_liunian_query(subject: dict, start_year: int, year_count: int, life_topics: list[str]) -> dict:
    """Subject + start/count -> combined Bazi and Ziwei annual assertions."""
    from counsel.natal.tools.analytics import _analyze_liunian

    subject = _validate_subject(subject, "subject")
    natal_chart = _build_natal_chart(subject)
    selected_yongshen = published_yongshen(resolve_yongshen(natal_chart["bazi"]))
    natal_chart["_selected_yongshen"] = {
        "selected": selected_yongshen["selected_yongshen"],
        "status": selected_yongshen["status"],
    }
    result = _analyze_liunian(
        natal_chart,
        {
            "life_topics": life_topics,
            "start_year": start_year,
            "year_count": year_count,
        },
        validate_pan=False,
    )
    from counsel.natal.tools.analytics import apply_age_scope

    return apply_age_scope(result, subject, life_topics)


def _report_topic_evidence(
    life_topics: list[str],
    natal: dict,
    years: list[dict],
) -> list[dict]:
    """Project stable assertion IDs by requested topic; no semantic merging."""
    index: list[dict] = []
    for topic in life_topics:
        natal_ids = {
            technique: [
                item["assertion_id"]
                for item in natal[technique]["assertions"]
                if topic in item["life_topics"]
            ]
            for technique in ("bazi", "ziwei")
        }
        annual: list[dict] = []
        for year_result in years:
            if "error" in year_result:
                annual.append(
                    {
                        "year": year_result["year"],
                        "bazi_assertion_ids": [],
                        "ziwei_assertion_ids": [],
                        "error_code": year_result["error"]["code"],
                    }
                )
                continue
            annual.append(
                {
                    "year": year_result["year"],
                    "bazi_assertion_ids": [
                        item["assertion_id"]
                        for item in year_result["bazi"]["assertions"]
                        if topic in item["life_topics"]
                    ],
                    "ziwei_assertion_ids": [
                        item["assertion_id"]
                        for item in year_result["ziwei"]["assertions"]
                        if topic in item["life_topics"]
                    ],
                }
            )
        index.append(
            {
                "topic": topic,
                "natal_bazi_assertion_ids": natal_ids["bazi"],
                "natal_ziwei_assertion_ids": natal_ids["ziwei"],
                "annual": annual,
            }
        )
    return index


def _report_degradations(
    yongshen: dict,
    life_topics: list[str],
    evidence_index: list[dict],
    years: list[dict],
    age_scope: dict | None = None,
) -> list[dict]:
    """Return only machine-checkable coverage failures; never invent a judgment."""
    degradations: list[dict] = []
    if yongshen["status"] != "resolved":
        degradations.append(
            {
                "code": "YONGSHEN_NOT_RESOLVED",
                "detail": f"用神状态为 {yongshen['status']}；相关喜忌结论须降级表述。",
            }
        )
    for year_result in years:
        if "error" in year_result:
            degradations.append(
                {
                    "code": "ANNUAL_YEAR_FAILED",
                    "detail": f"{year_result['year']} 年流年计算失败，该年应期不可用。",
                }
            )
    for topic, item in zip(life_topics, evidence_index, strict=True):
        if age_scope and topic in age_scope["withheld_topics"]:
            degradations.append(
                {
                    "code": "AGE_SCOPE_FILTERED",
                    "detail": f"主题 {topic} 属成人域；未满 18 岁不输出断语。",
                }
            )
            continue
        has_natal = bool(
            item["natal_bazi_assertion_ids"] or item["natal_ziwei_assertion_ids"]
        )
        has_annual = any(
            year["bazi_assertion_ids"] or year["ziwei_assertion_ids"]
            for year in item["annual"]
        )
        if not has_natal and not has_annual:
            degradations.append(
                {
                    "code": "TOPIC_NO_ASSERTIONS",
                    "detail": f"主题 {topic} 在当前请求范围内没有命中断语。",
                }
            )
    return degradations


def natal_report_pack(subject: dict, window: dict, life_topics: list[str]) -> dict:
    """Build one deterministic pack from one chart, one yongshen, and one query set."""
    from counsel.contracts.common import FlowWindow
    from counsel.contracts.upstream import natal_chart_view
    from counsel.natal.tools.analytics import _analyze_liunian

    subject = _validate_subject(subject, "subject")
    window_data = FlowWindow.model_validate(window)
    if window_data.scope != "liu_nian":
        raise ValueError("natal_report_pack 只支持 window.scope=liu_nian")
    start_year = int(window_data.start.date[:4])

    chart = _build_natal_chart(subject)
    yongshen = published_yongshen(resolve_yongshen(chart["bazi"]))
    factor_snapshots = _factor_snapshots_for_chart(chart, yongshen)
    natal = _natal_query_from_snapshots(factor_snapshots, life_topics)
    if natal["natal_chart_digest"] != chart["natal_chart_digest"]:
        raise ValueError("natal report pack digest mismatch")

    annual_chart = dict(chart)
    annual_chart["_selected_yongshen"] = {
        "selected": yongshen["selected_yongshen"],
        "status": yongshen["status"],
    }
    annual = _analyze_liunian(
        annual_chart,
        {
            "life_topics": life_topics,
            "start_year": start_year,
            "year_count": window_data.count,
        },
        validate_pan=False,
    )
    from counsel.natal.tools.analytics import apply_age_scope

    annual = apply_age_scope(annual, subject, life_topics)
    if annual["natal_chart_digest"] != chart["natal_chart_digest"]:
        raise ValueError("annual report digest mismatch")

    evidence_index = _report_topic_evidence(
        life_topics,
        natal,
        annual["years"],
    )
    # The runtime chart is canonical; the report pack publishes the product
    # projection.  Keep the raw chart internally for digest/annual analysis.
    published_chart = natal_chart_view().validate_python(chart)
    return {
        "natal_chart_digest": chart["natal_chart_digest"],
        "chart": published_chart,
        "yongshen": yongshen,
        "natal": natal,
        "years": annual["years"],
        "evidence_index": evidence_index,
        "degradations": _report_degradations(
            yongshen,
            life_topics,
            evidence_index,
            annual["years"],
            annual.get("age_scope"),
        ),
    }
