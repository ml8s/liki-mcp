"""Input-helper tools backed by the MingliGo domain API.

These are deliberately narrow: they resolve facts needed to compose a subject.
Raw charts and life readings are never exposed on the counsel surface.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from counsel.contracts.schema import ToolContract


class TimeNowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    timezone: Annotated[
        str, Field(min_length=1, description="IANA 时区，如 Asia/Shanghai；不得编造。")
    ]


class CityInfoInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    city: Annotated[
        str, Field(min_length=1, description="城市名称；同名地区可用省/市限定。")
    ]
    locale: Literal["zh-Hans", "zh-Hant", "en"] | None = Field(
        default=None, description="显示语言。"
    )


class LunarDate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    year: Annotated[int, Field(ge=1900, le=2100)]
    month: Annotated[int, Field(ge=1, le=12)]
    day: Annotated[int, Field(ge=1, le=30)]
    leap: bool = False


class TimeRange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: Annotated[str, Field(pattern=r"^\d{2}:\d{2}(:\d{2})?$")]
    end: Annotated[str, Field(pattern=r"^\d{2}:\d{2}(:\d{2})?$")]


class LongitudeRange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    west: Annotated[float, Field(ge=-180, le=180)]
    east: Annotated[float, Field(ge=-180, le=180)]


class SubjectCandidateReason(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason_kind: str = Field(description="候选原因类型。")
    explanation: str = Field(description="候选原因说明。")


class SubjectCandidatesInput(BaseModel):
    """MingliGo 的 subject_candidates 输入契约投影。"""

    model_config = ConfigDict(extra="forbid")
    calendar_kind: Literal["solar", "lunar"]
    recorded_date: str | None = Field(default=None, description="公历日期 YYYY-MM-DD。")
    recorded_lunar: LunarDate | None = None
    record_timezone: str = Field(min_length=1, description="记录时间所在 IANA 时区。")
    longitude: Annotated[float, Field(ge=-180, le=180)]
    subject_gender: Literal["male", "female"]
    longitude_range: LongitudeRange | None = None
    recorded_time: str | None = None
    recorded_shichen: str | None = None
    recorded_time_range: TimeRange | None = None


class TimeNowOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    local_standard_time: str


class CityCandidate(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str
    region: str
    city: str | None = None
    country: str | None = None
    level: str
    longitude: float
    latitude: float
    timezone: str | None = None


class CityInfoOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidates: list[CityCandidate]


class SubjectCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: dict[str, Any]
    reasons: list[SubjectCandidateReason]


class SubjectCandidatesOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidates: list[SubjectCandidate]


TOOL_TIME_NOW = ToolContract(
    name="time_now",
    description="按用户提供的 IANA 时区读取标准时间；不得用进程本地时间或用户声称时间代替。",
    input=TimeNowInput,
    output=TimeNowOutput,
    output_description="当前标准时间事实。",
)

TOOL_CITY_INFO = ToolContract(
    name="city_info",
    description="把用户提供的地点解析为候选地点；多于一个候选时必须由用户确认。",
    input=CityInfoInput,
    output=CityInfoOutput,
    output_description="地点候选事实。",
)

TOOL_SUBJECT_CANDIDATES = ToolContract(
    name="subject_candidates",
    description="把模糊出生时间归一化为候选 subject；多候选时必须让用户确认，不得静默选择。",
    input=SubjectCandidatesInput,
    output=SubjectCandidatesOutput,
    output_description="出生时间候选事实。",
)

INPUT_HELPER_TOOLS = [TOOL_TIME_NOW, TOOL_CITY_INFO, TOOL_SUBJECT_CANDIDATES]

__all__ = [
    "INPUT_HELPER_TOOLS",
    "TOOL_CITY_INFO",
    "TOOL_SUBJECT_CANDIDATES",
    "TOOL_TIME_NOW",
]
