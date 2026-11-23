"""问卦层的统一 MingliGo 引擎访问层。"""

# REST 引擎客户端（counsel 统一走 API）
from counsel.mingligo_client import MingligoAPIError, call  # noqa: E402

# Domain code historically used this name; the transport is REST.
RPCError = MingligoAPIError



def mingligo_data(method: str, params: dict) -> dict:
    response = call(method, params)
    if not isinstance(response, dict) or not isinstance(response.get("data"), dict):
        raise RPCError(f"{method}: MingliGo response missing data object")
    return response["data"]
