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
    west: Annotated[float, Field(ge=-180, le=180, description="地点西界经度。")]
    east: Annotated[float, Field(ge=-180, le=180, description="地点东界经度。")]


class SubjectCandidateReason(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason_kind: str = Field(description="候选原因类型。")
    explanation: str = Field(description="候选原因说明。")


class SolarWallClockSubjectInput(BaseModel):
    """公历日期 + 当地壁钟精确时间。"""

    model_config = ConfigDict(extra="forbid")
    calendar_kind: Literal["solar"] = Field(
        description="壁钟日期口径：公历。", examples=["solar"]
    )
    recorded_date: Annotated[
        str,
        Field(
            pattern=r"^\d{4}-\d{2}-\d{2}$",
            description="公历日期 YYYY-MM-DD。",
            examples=["1990-05-20"],
        ),
    ]
    recorded_time: Annotated[
        str,
        Field(
            pattern=r"^\d{2}:\d{2}(:\d{2})?$",
            description="当地壁钟时间 HH:MM 或 HH:MM:SS。",
            examples=["12:00"],
        ),
    ]
    record_timezone: Annotated[
        str,
        Field(
            min_length=1,
            description="记录时间所在 IANA 时区。",
            examples=["Asia/Shanghai"],
        ),
    ]
    longitude: Annotated[
        float,
        Field(
            ge=-180,
            le=180,
            description="地点经度；来自用户确认地点或地点检索结果。",
            examples=[116.4],
        ),
    ]
    subject_gender: Literal["male", "female"] = Field(
        description="性别；来自用户明确事实。", examples=["male"]
    )
    longitude_range: LongitudeRange | None = Field(
        default=None, description="地点行政范围（东西经度）；可选。"
    )


class LunarWallClockSubjectInput(BaseModel):
    """农历日期 + 当地壁钟精确时间。"""

    model_config = ConfigDict(extra="forbid")
    calendar_kind: Literal["lunar"] = Field(
        description="壁钟日期口径：农历。", examples=["lunar"]
    )
    recorded_lunar: LunarDate = Field(
        description="农历日期（含闰月标记 leap）。",
        examples=[{"year": 1990, "month": 4, "day": 26}],
    )
    recorded_time: Annotated[
        str,
        Field(
            pattern=r"^\d{2}:\d{2}(:\d{2})?$",
            description="当地壁钟时间 HH:MM 或 HH:MM:SS。",
            examples=["12:00"],
        ),
    ]
    record_timezone: Annotated[
        str,
        Field(
            min_length=1,
            description="记录时间所在 IANA 时区。",
            examples=["Asia/Shanghai"],
        ),
    ]
    longitude: Annotated[
        float,
        Field(
            ge=-180,
            le=180,
            description="地点经度；来自用户确认地点或地点检索结果。",
            examples=[116.4],
        ),
    ]
    subject_gender: Literal["male", "female"] = Field(
        description="性别；来自用户明确事实。", examples=["male"]
    )
    longitude_range: LongitudeRange | None = Field(
        default=None, description="地点行政范围（东西经度）；可选。"
    )


class SolarShichenSubjectInput(BaseModel):
    """公历日期 + 已知时辰。"""

    model_config = ConfigDict(extra="forbid")
    calendar_kind: Literal["solar"] = Field(
        description="壁钟日期口径：公历。", examples=["solar"]
    )
    recorded_date: Annotated[
        str,
        Field(
            pattern=r"^\d{4}-\d{2}-\d{2}$",
            description="公历日期 YYYY-MM-DD。",
            examples=["1990-05-20"],
        ),
    ]
    recorded_shichen: str = Field(
        min_length=1,
        description="已知时辰（真太阳时基，2 小时），如“午时”。",
        examples=["午时"],
    )
    record_timezone: Annotated[
        str,
        Field(
            min_length=1,
            description="记录时间所在 IANA 时区。",
            examples=["Asia/Shanghai"],
        ),
    ]
    longitude: Annotated[
        float,
        Field(
            ge=-180,
            le=180,
            description="地点经度；来自用户确认地点或地点检索结果。",
            examples=[116.4],
        ),
    ]
    subject_gender: Literal["male", "female"] = Field(
        description="性别；来自用户明确事实。", examples=["male"]
    )
    longitude_range: LongitudeRange | None = Field(
        default=None, description="地点行政范围（东西经度）；可选。"
    )


class SolarTimeRangeSubjectInput(BaseModel):
    """公历日期 + 同日民用时间区间。"""

    model_config = ConfigDict(extra="forbid")
    calendar_kind: Literal["solar"] = Field(
        description="壁钟日期口径：公历。", examples=["solar"]
    )
    recorded_date: Annotated[
        str,
        Field(
            pattern=r"^\d{4}-\d{2}-\d{2}$",
            description="公历日期 YYYY-MM-DD。",
            examples=["1990-05-20"],
        ),
    ]
    recorded_time_range: TimeRange = Field(
        description="同日民用时间区间；start 含端点，end 不含端点。",
        examples=[{"start": "11:00", "end": "13:00"}],
    )
    record_timezone: Annotated[
        str,
        Field(
            min_length=1,
            description="记录时间所在 IANA 时区。",
            examples=["Asia/Shanghai"],
        ),
    ]
    longitude: Annotated[
        float,
        Field(
            ge=-180,
            le=180,
            description="地点经度；来自用户确认地点或地点检索结果。",
            examples=[116.4],
        ),
    ]
    subject_gender: Literal["male", "female"] = Field(
        description="性别；来自用户明确事实。", examples=["male"]
    )
    longitude_range: LongitudeRange | None = Field(
        default=None, description="地点行政范围（东西经度）；可选。"
    )


SubjectCandidatesInput = (
    SolarWallClockSubjectInput
    | LunarWallClockSubjectInput
    | SolarShichenSubjectInput
    | SolarTimeRangeSubjectInput
)


class TimeNowOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    local_standard_time: str = Field(description="请求时区的当前标准时间。")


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
    candidates: list[CityCandidate] = Field(description="地点候选列表。")


class SubjectCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: dict[str, Any]
    reasons: list[SubjectCandidateReason]


class SubjectCandidatesOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidates: list[SubjectCandidate] = Field(
        description="出生时间候选列表；多候选时必须让用户确认。"
    )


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
    "LunarWallClockSubjectInput",
    "SolarShichenSubjectInput",
    "SolarTimeRangeSubjectInput",
    "SolarWallClockSubjectInput",
    "SubjectCandidatesInput",
    "TOOL_CITY_INFO",
    "TOOL_SUBJECT_CANDIDATES",
    "TOOL_TIME_NOW",
]
