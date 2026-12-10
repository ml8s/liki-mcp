"""Shared input primitives for the Counsel MCP product surface."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"
TIME_PATTERN = r"^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$"


class CivilDateTime(BaseModel):
    """Unresolved civil date/time; the backend owns standard-time resolution."""

    model_config = ConfigDict(extra="forbid")
    date: Annotated[str, Field(pattern=DATE_PATTERN, description="公历日期。")]
    time: Annotated[
        str,
        Field(
            pattern=TIME_PATTERN,
            description="24 小时制当地时间；流时与占问起局必填。",
        ),
    ] | None = None
    timezone: Annotated[str, Field(min_length=1, description="IANA 时区，如 Asia/Shanghai。")]


class QueryLocation(BaseModel):
    """Explicit query-site longitude, never confused with birth longitude."""

    model_config = ConfigDict(extra="forbid")
    longitude: Annotated[float, Field(ge=-180, le=180, description="查询地经度。")]


FlowScope = Literal["liu_nian", "liu_yue", "liu_ri", "liu_shi"]


class FlowWindow(BaseModel):
    """Unified flow-chart selector: choose the period family, not separate tools."""

    model_config = ConfigDict(extra="forbid")
    scope: FlowScope = Field(description="流盘层级：流年、流月、流日或流时。")
    start: CivilDateTime = Field(description="序列起点。")
    count: Annotated[int, Field(ge=1, le=50, description="连续序列数量。")] = 1
    longitude: Annotated[float, Field(ge=-180, le=180)] | None = Field(
        default=None,
        description="查询地经度；流日与流时必填。",
    )

    @model_validator(mode="after")
    def _require_scope_facts(self) -> FlowWindow:
        if self.scope in {"liu_ri", "liu_shi"} and self.longitude is None:
            raise ValueError(f"{self.scope} 必须提供 query-site longitude")
        if self.scope == "liu_shi" and self.start.time is None:
            raise ValueError("liu_shi 必须提供 start.time")
        return self


class DateWindow(BaseModel):
    """Bounded civil-date window for calendar facts."""

    model_config = ConfigDict(extra="forbid")
    scope: Literal["liu_ri"] = Field(description="日级日期窗口。")
    start: CivilDateTime = Field(description="日期序列起点。")
    count: Annotated[int, Field(ge=1, le=30, description="连续日期数量。")] = 30


class EventContext(BaseModel):
    """Unified event context for QiMen and LiuYao casting."""

    model_config = ConfigDict(extra="forbid")
    start: CivilDateTime = Field(description="事件起局 / 起卦时间。")
    longitude: Annotated[float, Field(ge=-180, le=180, description="事件地点经度。")]

    @model_validator(mode="after")
    def _require_instant(self) -> EventContext:
        if self.start.time is None:
            raise ValueError("event context 必须提供 start.time")
        return self


__all__ = [
    "CivilDateTime",
    "DateWindow",
    "EventContext",
    "FlowScope",
    "FlowWindow",
    "QueryLocation",
]
