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
    analysis = chart.get("analysis")
    if not isinstance(analysis, dict):
        raise ValueError("MingliGo returned liuyao.chart without chart.analysis")

    factors = project_factors(
        casting=casting,
        chart=chart,
        analysis=analysis,
    )
    factors["liuyao_chart"] = chart
    return {"factors": factors}
