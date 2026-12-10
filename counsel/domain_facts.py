"""Product adapters for calendar and Feng Shui fact transactions."""

from __future__ import annotations

from counsel.contracts.common import CivilDateTime, DateWindow
from counsel.mingligo_client import call
from counsel.time_resolution import resolve_standard_time

Guas = ("坎", "坤", "震", "巽", "乾", "兑", "艮", "离")


def _guas(arguments) -> dict[str, str]:
    return {
        "ming_gua": arguments["ming_gua"],
        "men_gua": arguments["men_gua"],
        "master_gua": arguments["master_gua"],
        "stove_gua": arguments["stove_gua"],
    }


def huangli_ask(**arguments) -> dict:
    """Bounded event -> consecutive canonical almanac-day facts."""
    window = DateWindow.model_validate(arguments["window"])
    return call(
        "huangli_days",
        {
            "event": arguments["event"],
            "standard_time": resolve_standard_time(window.start),
            "count": window.count,
        },
    )["data"]


def fengshui_ask(**arguments) -> dict:
    """One Feng Shui mode -> one canonical MingliGo domain View."""
    mode = arguments["mode"]
    if mode in {"xuankong_chart", "xuankong_liunian"}:
        arguments["start"] = CivilDateTime.model_validate(arguments["start"])
    if mode == "bazhai_chart":
        subject = arguments["subject"]
        params = {
            "subject": {
                "standard_time": subject["standard_time"],
                "gender": subject["gender"],
            }
        }
        method = "bazhai_chart"
    elif mode == "bazhai_layout":
        params = _guas(arguments)
        method = "bazhai_layout"
    elif mode == "xuankong_chart":
        params = {
            "standard_time": resolve_standard_time(arguments["start"]),
            "zuo_shan": arguments["zuo_shan"],
            "xiang_shan": arguments["xiang_shan"],
        }
        method = "xuankong_chart"
    elif mode == "xuankong_liunian":
        params = {
            "standard_time": resolve_standard_time(arguments["start"]),
            "zuo_shan": arguments["zuo_shan"],
            "xiang_shan": arguments["xiang_shan"],
            "count": arguments["count"],
        }
        method = "xuankong_liunian"
    else:  # The contract enum is fail-closed; this is defensive only.
        raise ValueError(f"unsupported Feng Shui mode: {mode}")
    data = call(method, params)["data"]
    return {"mode": mode, "data": data}
