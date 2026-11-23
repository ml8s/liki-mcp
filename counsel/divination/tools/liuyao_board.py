"""六爻因子投影编排：调用 MingliGo 排盘并投影 case 内部因子。"""

from typing import Any

from counsel.divination.tools.divination_rpc import mingligo_data
from counsel.divination.tools.liuyao_factors import project_factors
from counsel.guards import require_object


def factors(
    *,
    event: dict,
) -> dict:
    """排盘并返回 MingliGo raw chart 与稳定因子投影。"""
    require_object(event, "event")
    casting = event.get("casting")
    context = event.get("casting_context")
    require_object(casting, "event.casting")
    require_object(context, "event.casting_context")

    params: dict[str, Any] = {
        "event": event,
    }
    result = mingligo_data("liuyao_chart", params)
    chart = result.get("chart")
    if not isinstance(chart, dict):
        raise ValueError("MingliGo returned liuyao.chart without chart view")
    # 命理域 View 已把 analysis 拆为独立命理子域；在此重组为投影层兼容的 analysis 视图。
    analysis = {
        "dong_yao_relations": (chart.get("dong_yao_guan_xi") or {}).get("relations", []),
        "moving_transformations": (chart.get("dong_yao_guan_xi") or {}).get("transformations", []),
        "hidden_lines": (chart.get("fu_shen") or {}).get("fu_shen_biao", []),
        "branch_relation_facts": (chart.get("zhi_guan_xi") or {}).get("guan_xi", []),
        "day_clash_facts": (chart.get("zhi_guan_xi") or {}).get("day_clashes", []),
        "san_he_candidates": (chart.get("ge_ju") or {}).get("san_he_candidates", []),
        "timing_candidates": (chart.get("shi_qi") or {}).get("candidates", []),
        "yong_shen_force_chain": (chart.get("yong_shen") or {}).get("liang_chain"),
        "yong_shen_candidates": (chart.get("yong_shen") or {}).get("candidates", []),
        "conflicts": (chart.get("mao_dun_xin_hao") or {}).get("signals", []),
        "tomb_school": (chart.get("fang_fa_kou_jing") or {}).get("mu_ku_liu_pai"),
    }

    factors = project_factors(
        casting=casting,
        chart=chart,
        analysis=analysis,
    )
    factors["liuyao_chart"] = chart
    return {"factors": factors}
