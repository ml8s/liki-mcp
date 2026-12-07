"""Counsel 内部使用的 MingliGo 排盘 RPC helper。"""

from counsel.mingligo_client import MingligoAPIError, call

# Domain code historically used this name; the transport is REST.
RPCError = MingligoAPIError

MAX_LIUNIAN_BATCH = 50

def _bazi_chart(subject: dict) -> dict:
    return call("bazi_chart", {"subject": subject})["data"]


def _ziwei_chart(subject: dict) -> dict:
    return call("ziwei_chart", {"subject": subject})["data"]


_SERIES_ROOTS = {
    "bazi_liunian": "liu_nian",
    "ziwei_liunian": "liu_nian",
}


def _series_items(tool: str, data: object) -> list:
    root = _SERIES_ROOTS.get(tool)
    if root and isinstance(data, dict) and isinstance(data.get(root), list):
        return data[root]
    raise RPCError(f"{tool}: MingliGo series response must contain {root}")


_CURRENT_YEAR_LONGITUDE = 120.0
_CURRENT_YEAR_GENDER = "male"


def time_now(timezone: str) -> dict:
    """引擎当前时间；timezone 必填。"""
    if not timezone:
        raise ValueError("timezone is required")
    return call("time_now", {"timezone": timezone})["data"]


def current_years(timezone: str) -> tuple[int, int]:
    """返回八字立春年号和紫微农历年号。两次流盘并行调用。"""
    payload = time_now(timezone)
    standard = payload.get("local_standard_time")
    if not standard:
        raise ValueError("time.now 返回缺少 local_standard_time")
    subject = {
        "standard_time": standard,
        "longitude": _CURRENT_YEAR_LONGITUDE,
        "gender": _CURRENT_YEAR_GENDER,
    }
    params = {"subject": subject, "standard_time": standard, "count": 1}

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as executor:
        bazi_future = executor.submit(call, "bazi_liunian", params)
        ziwei_future = executor.submit(call, "ziwei_liunian", params)
        bazi_items = _series_items("bazi_liunian", bazi_future.result()["data"])
        ziwei_items = _series_items("ziwei_liunian", ziwei_future.result()["data"])

    bazi_item = bazi_items[0]
    ziwei_item = ziwei_items[0]
    bazi_jie = bazi_item.get("jie_xian") or {}
    bazi_year = ((bazi_jie.get("nian_jie") or {}).get("lichun_year")
                 or (bazi_item.get("gong_li") or {}).get("year"))
    if not bazi_year:
        raise ValueError("bazi_liunian 返回缺少 nian_jie.lichun_year")
    lunar_year = (ziwei_item.get("nian_jie") or {}).get("lunar_year")
    if not lunar_year:
        raise ValueError("ziwei_liunian 返回缺少 nian_jie.lunar_year")
    return int(bazi_year), int(lunar_year)


def _bazi_liunian_range(subject: dict, start_year: int, count: int) -> list[dict]:
    if not 0 < count <= MAX_LIUNIAN_BATCH:
        raise ValueError(f"count 必须在 1-{MAX_LIUNIAN_BATCH} 之间：{count}")
    result = call("bazi_liunian", {
        "subject": subject,
        "standard_time": f"{start_year:04d}-06-15T12:00:00+08:00",
        "count": count,
    })
    return _liunian_range_items("bazi_liunian", result, count)


def _ziwei_liunian_range(subject: dict, start_lunar_year: int, count: int) -> list[dict]:
    if not 0 < count <= MAX_LIUNIAN_BATCH:
        raise ValueError(f"count 必须在 1-{MAX_LIUNIAN_BATCH} 之间：{count}")
    result = call("ziwei_liunian", {
        "subject": subject,
        "standard_time": f"{start_lunar_year:04d}-06-15T12:00:00+08:00",
        "count": count,
    })
    return _liunian_range_items("ziwei_liunian", result, count)


def _ziwei_xiaoxian_range(subject: dict, start_year: int, count: int) -> list[dict]:
    if not 0 < count <= MAX_LIUNIAN_BATCH:
        raise ValueError(f"count 必须在 1-{MAX_LIUNIAN_BATCH} 之间：{count}")
    result = call("ziwei_xiaoxian", {
        "subject": subject,
        "standard_time": f"{start_year:04d}-06-15T12:00:00+08:00",
        "count": count,
    })
    return _xiaoxian_range_items(result, count)


def _xiaoxian_range_items(result: object, count: int) -> list[dict]:
    if not isinstance(result, dict):
        raise RPCError("ziwei_xiaoxian: MingliGo response must be an object")
    data = result.get("data", result)
    if not isinstance(data, dict):
        raise RPCError("ziwei_xiaoxian: MingliGo response data must be an object")
    items = data.get("xiao_xian")
    if not isinstance(items, list) or len(items) != count:
        actual = "non-array" if not isinstance(items, list) else str(len(items))
        raise RPCError(f"ziwei_xiaoxian: expected {count} items, got {actual}")
    required = ("xu_sui", "gong_idx", "gong_ming", "gong_zhi", "nian_jie")
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise RPCError(f"ziwei_xiaoxian: item {index} must be an object")
        missing = [field for field in required if item.get(field) is None]
        if missing:
            raise RPCError(f"ziwei_xiaoxian: item {index} missing {missing}")
    return items


def _liunian_range_items(tool: str, result: object, count: int) -> list[dict]:
    if not isinstance(result, dict):
        raise RPCError(f"{tool}: MingliGo response must be an object")
    data = result.get("data", result)
    if not isinstance(data, dict):
        raise RPCError(f"{tool}: MingliGo response data must be an object")
    root = _SERIES_ROOTS.get(tool, "liu_nian")
    items = data.get(root)
    if items is None and count == 1:
        items = [data]
    if not isinstance(items, list) or len(items) != count:
        actual = "non-array" if not isinstance(items, list) else str(len(items))
        raise RPCError(f"{tool}: MingliGo response expected {count} items, got {actual}")
    if any(not isinstance(item, dict) for item in items):
        raise RPCError(f"{tool}: MingliGo response items must be objects")
    for index, item in enumerate(items):
        liu_qi = item.get("liu_qi") or {}
        required = ("gan", "zhi") if tool == "bazi_liunian" else ("zhi",)
        missing = [field for field in required if not liu_qi.get(field)]
        if missing:
            raise RPCError(f"{tool}: MingliGo item {index} missing liu_qi.{missing}")
    return items
