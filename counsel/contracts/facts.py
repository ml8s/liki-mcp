"""Fact-surface contracts for almanac and Feng Shui business transactions."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from counsel.contracts.common import CivilDateTime, DateWindow
from counsel.contracts.natal import NatalSubjectInput
from counsel.contracts.schema import ToolContract


class HuangliAskInput(BaseModel):
    """One bounded almanac date-selection transaction."""

    model_config = ConfigDict(extra="forbid")
    event: Literal[
        "wedding", "engage", "opening", "sign", "move", "travel", "build",
        "exam", "medical", "sacrifice", "cleaning", "renovation",
        "bed_install", "income", "funeral",
    ] = Field(description="黄历事项；表外事项不得自行映射。")
    window: DateWindow = Field(description="黄历日期范围。")


class HuangliAskOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    days: list[dict[str, Any]] | None = Field(description="逐日黄历事实。")


class BazhaiChartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["bazhai_chart"] = Field(description="八宅命卦事实。")
    subject: NatalSubjectInput = Field(description="已归一化的出生主体。")


BazhaiGua = Literal["坎", "坤", "震", "巽", "乾", "兑", "艮", "离"]


class BazhaiLayoutInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["bazhai_layout"] = Field(description="八宅布局事实。")
    ming_gua: BazhaiGua = Field(description="命卦。")
    men_gua: BazhaiGua = Field(description="门卦。")
    master_gua: BazhaiGua = Field(description="主卧卦。")
    stove_gua: BazhaiGua = Field(description="灶卦。")


class XiangShanMixin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    zuo_shan: Annotated[int, Field(ge=0, le=23, description="坐山，二十四山 index。")]
    xiang_shan: Annotated[int, Field(ge=0, le=23, description="向山；必须与坐山相对。")]


class XuankongChartInput(XiangShanMixin):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["xuankong_chart"] = Field(description="玄空排盘事实。")
    start: CivilDateTime = Field(description="宅运起盘时间。")


class XuankongLiunianInput(XiangShanMixin):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["xuankong_liunian"] = Field(description="玄空流年事实。")
    start: CivilDateTime = Field(description="流年选择时间。")
    count: Annotated[int, Field(ge=1, le=50, description="连续查询年数。")] = 1


FengShuiInput = Annotated[
    BazhaiChartInput
    | BazhaiLayoutInput
    | XuankongChartInput
    | XuankongLiunianInput,
    Field(discriminator="mode"),
]


class FengShuiOutput(BaseModel):
    """Deterministic Feng Shui facts; no advisory payload is synthesized here."""

    model_config = ConfigDict(extra="forbid")
    mode: Literal[
        "bazhai_chart", "bazhai_layout", "xuankong_chart", "xuankong_liunian"
    ] = Field(description="返回的风水事实类型。")
    data: dict[str, Any] = Field(description="MingliGo canonical domain View。")


TOOL_HUANGLI_ASK_DESCRIPTION = (
    "按受控事项查询连续黄历日期适配事实。日期由后端归一为当地标准时间；"
    "本方法只回答历法适配，不预测现实结果。需要个人流日时编排 natal_liupan。"
)

TOOL_HUANGLI_ASK = ToolContract(
    name="huangli_ask",
    description=TOOL_HUANGLI_ASK_DESCRIPTION,
    input=HuangliAskInput,
    output=HuangliAskOutput,
    output_description="连续黄历日期事实。",
)

TOOL_FENGSHUI_ASK_DESCRIPTION = (
    "返回八宅命卦、八宅布局、玄空排盘或玄空流年的确定性领域事实。"
    "坐向必须来自用户确认；玄空向山必须与坐山相对。本方法不做综合布局断语。"
)

TOOL_FENGSHUI_ASK = ToolContract(
    name="fengshui_ask",
    description=TOOL_FENGSHUI_ASK_DESCRIPTION,
    input=FengShuiInput,
    output=FengShuiOutput,
    output_description="风水领域事实。",
    annotations={"readOnlyHint": True, "idempotentHint": True},
)

FACT_TOOLS = (TOOL_HUANGLI_ASK, TOOL_FENGSHUI_ASK)

__all__ = [
    "FACT_TOOLS",
    "TOOL_FENGSHUI_ASK",
    "TOOL_HUANGLI_ASK",
]
