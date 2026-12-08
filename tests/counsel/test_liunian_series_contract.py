"""MingliGo liunian series keys must match the factors layer without aliases."""

from counsel.contracts.ziwei import Palace, ZiweiXiaoxianItem
from counsel.natal.tools.charts import (
    _bazi_liunian_range,
    _ziwei_liunian_range,
    _ziwei_xiaoxian_range,
)
from counsel.natal.tools.factors import (
    evaluate_liunian_snap_from_natal_chart,  # noqa: E402
    prepare_natal_context,  # noqa: E402
)
from counsel.natal.tools.natal_judgment import _build_natal_chart  # noqa: E402


def _subject() -> dict:
    return {
        "standard_time": "1990-05-20T11:49:00+08:00",
        "longitude": 116.4,
        "gender": "male",
    }


def test_bazi_liunian_series_exposes_canonical_gan_zhi() -> None:
    items = _bazi_liunian_range(_subject(), 2026, 2)
    assert len(items) == 2
    assert items[0]["liu_qi"]["gan"] and items[0]["liu_qi"]["zhi"]
    assert items[1]["liu_qi"]["gan"] != items[0]["liu_qi"]["gan"] or items[1]["liu_qi"]["zhi"] != items[0]["liu_qi"]["zhi"]


def test_ziwei_liunian_series_exposes_canonical_gan_zhi() -> None:
    items = _ziwei_liunian_range(_subject(), 2026, 2)
    assert len(items) == 2
    assert items[0]["liu_qi"]["zhi"]
    assert items[1]["liu_qi"]["zhi"] != items[0]["liu_qi"]["zhi"]


def test_ziwei_xiaoxian_series_exposes_canonical_fields() -> None:
    items = _ziwei_xiaoxian_range(_subject(), 2026, 3)
    assert len(items) == 3
    expected_palaces = {p for p in Palace.__args__}
    for i, raw in enumerate(items):
        item = ZiweiXiaoxianItem.model_validate(raw)
        assert item.xu_sui >= 1
        assert item.nian_jie.lunar_year == 2026 + i
        assert item.gong_ming in expected_palaces
        assert item.nian_jie.lunar_year_start
        assert item.nian_jie.lunar_year_end


def test_ziwei_xiaoxian_series_xu_sui_sequential() -> None:
    items = _ziwei_xiaoxian_range(_subject(), 2026, 5)
    xu_suis = [item["xu_sui"] for item in items]
    assert xu_suis == list(range(xu_suis[0], xu_suis[0] + 5))


def test_spouse_palace_value_has_annual_branch_cadence() -> None:
    natal_chart = _build_natal_chart(_subject())
    context = prepare_natal_context(
        natal_chart, factor_names={"流年配偶星值宫"}
    )
    assert context.evaluation.base["palace_ri"]["zhi"]
    hits = []
    for year, liunian_bazi in enumerate(
        _bazi_liunian_range(_subject(), 2026, 12), start=2026
    ):
        liunian = {"bazi": liunian_bazi, "ziwei": {}}
        snapshot = evaluate_liunian_snap_from_natal_chart(
            natal_chart, liunian, year=year,
            natal_context=context, factor_names={"流年配偶星值宫"},
        )
        if snapshot["八字"]["流年配偶星值宫"] == "命中":
            hits.append(liunian["bazi"]["liu_qi"]["zhi"])
    assert len(hits) == 1

def test_wire_fixture_locks_ziwei_chart_contract() -> None:
    """MingliGo ziwei_chart 真实响应必须被 ZiweiChart 严格解析（extra=forbid）。"""
    import json
    from pathlib import Path

    from counsel.contracts.ziwei import ZiweiChart

    fixture = Path(__file__).parent / 'wire' / 'mingligo_wire.json'
    wire = json.loads(fixture.read_text(encoding='utf-8'))
    chart = ZiweiChart.model_validate(wire['ziwei_chart'])
    assert chart.pai_pan_kou_jing.kou_jing.si_hua_school == 'quanshu_common'


def test_wire_fixture_locks_xiaoxian_contract() -> None:
    """MingliGo ziwei_xiaoxian 真实响应必须被 ZiweiXiaoxianOutput 严格解析。"""
    import json
    from pathlib import Path

    from counsel.contracts.ziwei import ZiweiXiaoxianOutput

    fixture = Path(__file__).parent / 'wire' / 'mingligo_wire.json'
    wire = json.loads(fixture.read_text(encoding='utf-8'))
    out = ZiweiXiaoxianOutput.model_validate(wire['ziwei_xiaoxian'])
    assert len(out.xiao_xian) == 2
    assert out.xiao_xian[0].xu_sui >= 1
