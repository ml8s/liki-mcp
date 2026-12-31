"""Natal tool contracts.

本模块是 natal 域工具契约的单一事实源：input/output schema、描述、枚举与
约束全部由此投影。
"""


import copy
from datetime import date
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, model_validator

from counsel.contracts.common import FlowWindow
from counsel.contracts.schema import (
    JSONSchemaContract,
    RFC3339FixedOffsetDateTime,
    ToolContract,
    unique_list,
)
from counsel.contracts.upstream import (
    natal_bond_view,
    natal_chart_view,
    natal_liupan_view,
)
from counsel.contracts.yongshen import SelectedYongShen


class NatalSubjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    standard_time: Annotated[
        RFC3339FixedOffsetDateTime,
        Field(
            description="出生地标准时间，RFC3339 fixed offset；来自用户明确事实或 subject_candidates 候选，不得编造。",
        ),
    ]
    longitude: Annotated[
        float,
        Field(ge=-180, le=180, description="出生地经度；来自用户确认地点、地点检索结果或既有事实。"),
    ]
    gender: Literal["male", "female"] = Field(description="性别；来自用户明确事实。")



# ── bazi_yongshen ──
TOOL_BAZI_YONGSHEN_DESCRIPTION = "schema 合法的已归一化出生主体 → 确定性唯一用神裁决。subject 可由用户明确事实组装，也可取自用户确认后的 subject_candidates；时间模糊或多候选时先归一化并确认。返回 status、selected_yongshen、conflicts、命中规则、格局上下文与 support_items；conflicts 非空或 status 需复核时不静默改选。只要原始八字盘时用 natal_chart；起名只消费 selected_yongshen.yong。"

class BaziYongshenInput(BaseModel):
    """八字用神裁决输入。"""

    model_config = ConfigDict(extra="forbid")
    subject: NatalSubjectInput = Field(description="已考时归一化的出生主体。")

TOOL_BAZI_YONGSHEN = ToolContract(
    name="bazi_yongshen",
    description=TOOL_BAZI_YONGSHEN_DESCRIPTION,
    input=BaziYongshenInput,
    output=SelectedYongShen,
    output_description="唯一用神裁决结果。",
)


# ── natal_query ──
TOOL_NATAL_QUERY_DESCRIPTION = "schema 合法的出生主体 + 人生问题 → 八字与紫微本命合参断语。subject 可由用户明确事实组装，也可取自用户确认后的 subject_candidates 候选；时间模糊或多候选时先归一化并确认。只要原始本命盘时改用 natal_chart；逐年流年断语用 natal_liunian_query。因子计算由服务端内部完成，不对外返回。"

LifeTopic = Literal[
    "marriage", "family", "children", "career", "wealth", "health", "mental",
    "study", "personality", "appearance", "origin", "relocation", "social",
    "property", "adversity", "chart_structure",
]
LifeTopicList = Annotated[
    unique_list[LifeTopic],
    Field(min_length=1, max_length=16, description="受控人生问题域闭集。"),
]


class AnalysisAgeScope(BaseModel):
    """The explicit analysis-age boundary applied to assertions."""

    model_config = ConfigDict(extra="forbid")
    as_of_date: date = Field(description="断语年龄投影使用的分析日期（ISO 日期）。")
    age_years: Annotated[int, Field(ge=0)] = Field(description="分析日周岁。")
    minor: bool = Field(description="分析日是否未满 18 周岁。")
    withheld_topics: list[LifeTopic] = Field(
        default_factory=list,
        description="未成年人被过滤的成人人生问题域。",
    )

class NatalQueryInput(BaseModel):
    """八字与紫微本命合参断语输入。"""

    model_config = ConfigDict(extra="forbid")
    subject: NatalSubjectInput = Field(description="已考时归一化的出生主体。")
    life_topics: LifeTopicList = Field(
        description="人生问题域。",
    )


class NatalAssertionEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    condition_group: int | None = Field(default=None, description="条件组编号。")
    factor: str = Field(description="命中的因子名。")
    expected: StrictStr | None = Field(default=None, description="因子期望值。")
    actual: StrictStr | None = Field(default=None, description="因子实际值。")
    gender_scope: Literal["男", "女"] | None = Field(
        default=None, description="性别专属因子的作用范围。",
    )


class NatalAssertionSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["assertion_table"] = Field(description="断语来源类型。")
    rule_domain: str = Field(description="断语规则在来源表中的命理领域。")
    basis: str = Field(description="规则依据。")
    classic_basis: str = Field(description="经典依据。")


class NatalAssertion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assertion_id: str = Field(
        description="Stable assertion id.",
    )
    life_topics: Annotated[list[LifeTopic], Field(min_length=1)] = Field(
        description="命中的受控人生问题域。",
    )
    rule_id: str = Field(description="命理断语规则 ID。")
    event_type: str = Field(description="事件类型。")
    event: str = Field(description="事件摘要。")
    conclusion: str = Field(
        description="Deterministic assertion conclusion.",
    )
    source: NatalAssertionSource = Field(
        description="断语规则来源与依据。",
    )
    evidence: list[NatalAssertionEvidence] = Field(
        default_factory=list,
        description="Factor evidence used by the rule.",
    )


class AssertionFilteredBy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic_not_selected: int = Field(ge=0, description="因所属领域未被选中而过滤的次数。")
    deduplicated: int = Field(ge=0, description="跨规则重复命中的去重次数。")
    condition_not_matched: int = Field(ge=0, description="因子前提未成立而未命中的候选断语数。")
    age_scope: int = Field(
        ge=0,
        description="因分析年龄边界整条过滤的断语数。",
    )


class AssertionCounts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    matched: int = Field(ge=0, description="来源断语命中次数。")
    returned: int = Field(ge=0, description="过滤后返回的断语数。")
    filtered: int = Field(ge=0, description="评估候选中未返回的数量。")
    filtered_by: AssertionFilteredBy = Field(description="过滤原因计数。")


class NatalSideResult(BaseModel):
    """One technique side of a combined natal result."""
    model_config = ConfigDict(extra="forbid")
    assertions: list[NatalAssertion] = Field(description="该侧命理断语结果。")
    counts: AssertionCounts = Field(description="命中、过滤与返回计数。")
    gated_assertion_ids: list[str] = Field(
        default_factory=list,
        description="因子前提未成立而未返回的稳定断语 ID。",
    )


class NatalQueryOutput(BaseModel):
    """Deterministic natal assertions for requested topics."""
    model_config = ConfigDict(extra="forbid")
    natal_chart_digest: Annotated[str, Field(pattern="^[a-f0-9]{64}$")] = Field(description="完整本命盘 SHA-256 摘要。")
    bazi: NatalSideResult = Field(description="八字本命断语。")
    ziwei: NatalSideResult = Field(description="紫微本命断语。")
    age_scope: AnalysisAgeScope = Field(description="本次断语使用的年龄投影边界。")

TOOL_NATAL_QUERY = ToolContract(
    name="natal_query",
    description=TOOL_NATAL_QUERY_DESCRIPTION,
    input=NatalQueryInput,
    output=NatalQueryOutput,
)


# ── natal_liunian_query ──
TOOL_LIUNIAN_QUERY_DESCRIPTION = "schema 合法出生主体 + window(life=liu_nian, start, count) + life_topics → 八字与紫微逐年流年合参断语。subject 必须来自用户确认事实或 subject_candidates；时间模糊先归一化确认。服务端内部计算因子；失败年保留结构化 error，不中断整批。流盘事实时用 natal_liupan，流月 / 流日 / 流时当前无断语层；本命断语用 natal_query。"


class LiunianQueryInput(BaseModel):
    """八字与紫微流年合参断语输入。"""

    model_config = ConfigDict(extra="forbid")
    subject: NatalSubjectInput = Field(description="已考时归一化的出生主体。")
    window: FlowWindow = Field(description="统一流年时间窗口；scope 必须为 liu_nian。")
    life_topics: LifeTopicList = Field(
        description="人生问题域（同 natal_query）。",
    )

    @model_validator(mode="after")
    def _require_annual_scope(self) -> "LiunianQueryInput":
        """This is the annual assertion layer; flow facts use natal_liupan."""
        if self.window.scope != "liu_nian":
            raise ValueError("natal_liunian_query 只支持 window.scope=liu_nian")
        return self


class LiunianYearError(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Literal["ENGINE_UNAVAILABLE"] = Field(description="错误码。")
    message: str = Field(description="错误信息。")


class LiunianSideResult(BaseModel):
    """One technique side of a combined yearly result."""
    model_config = ConfigDict(extra="forbid")
    assertions: list[NatalAssertion] = Field(description="该侧流年断语。")
    counts: AssertionCounts = Field(description="命中、过滤与返回计数。")
    gated_assertion_ids: list[str] = Field(
        default_factory=list,
        description="因子前提未成立而未返回的稳定断语 ID。",
    )


class LiunianYearSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid")
    year: int = Field(description="流年年号。")
    bazi: LiunianSideResult = Field(description="八字流年断语。")
    ziwei: LiunianSideResult = Field(description="紫微流年断语。")


class LiunianYearFailure(BaseModel):
    model_config = ConfigDict(extra="forbid")
    year: int = Field(description="流年年号。")
    error: LiunianYearError = Field(description="流年计算失败信息。")


LiunianYearResult = LiunianYearSuccess | LiunianYearFailure
class LiunianQueryOutput(BaseModel):
    """Deterministic Liunian assertions."""
    model_config = ConfigDict(extra="forbid")
    natal_chart_digest: Annotated[str, Field(pattern="^[a-f0-9]{64}$")] = Field(
        description="流年计算使用的完整本命盘摘要。",
    )
    years: list[LiunianYearResult] = Field(
        description="逐年流年结果。",
    )
    age_scope: AnalysisAgeScope = Field(description="本次断语使用的年龄投影边界。")

TOOL_LIUNIAN_QUERY = ToolContract(
    name="natal_liunian_query",
    description=TOOL_LIUNIAN_QUERY_DESCRIPTION,
    input=LiunianQueryInput,
    output=LiunianQueryOutput,
)



NATAL_TOOLS = (
    TOOL_BAZI_YONGSHEN,
    TOOL_NATAL_QUERY,
    TOOL_LIUNIAN_QUERY,
)


# ── natal_chart / natal_liupan / natal_bond ──


class NatalSubjectsInput(BaseModel):
    """Two canonical subjects for cross-chart facts."""

    model_config = ConfigDict(extra="forbid")
    a: NatalSubjectInput = Field(description="甲方：已归一化的出生主体。")
    b: NatalSubjectInput = Field(description="乙方：已归一化的出生主体。")


class NatalBondInput(BaseModel):
    """Canonical subject wrapper for cross-person chart facts."""

    model_config = ConfigDict(extra="forbid")
    subjects: NatalSubjectsInput = Field(description="甲乙双方已归一化的出生主体。")


class NatalChartInput(BaseModel):
    """Canonical subject wrapper for base chart facts."""

    model_config = ConfigDict(extra="forbid")
    subject: NatalSubjectInput = Field(description="已考时归一化的出生主体。")


class NatalLiupanInput(BaseModel):
    """Unified flow-chart selector for year/month/day/hour scopes."""

    model_config = ConfigDict(extra="forbid")
    subject: NatalSubjectInput = Field(description="已归一化的出生主体。")
    window: FlowWindow = Field(description="流盘层级与时间范围。")


TOOL_NATAL_CHART_DESCRIPTION = (
    "schema 合法的已归一化出生主体 → 八字与紫微本命盘产品事实。"
    "subject 来自用户明确事实或 subject_candidates 候选；多候选须先确认。"
    "本方法只返回确定性盘面事实，不做断语。本命断语用 natal_query。"
    "输出为产品事实投影：内部推导依据不发布，natal_chart_digest 仍锁定完整本命盘。"
)

TOOL_NATAL_LIUPAN_DESCRIPTION = (
    "schema 合法的已归一化出生主体 + 统一 flow window → 八字与紫微流盘事实。"
    "scope=liu_nian/liu_yue/liu_ri/liu_shi；本方法只返回确定性盘面事实，不做断语。"
    "当前仅有流年断语层，逐年断语用 natal_liunian_query。流日与流时必须提供查询地经度。"
)

TOOL_NATAL_BOND_DESCRIPTION = (
    "两个已归一化出生主体 → 八字与紫微交叉盘面事实。"
    "双方 subject 都必须来自用户确认事实或 subject_candidates；多候选须分别确认。"
    "本方法只返回合盘领域事实，不做关系断语。"
)


TOOL_NATAL_CHART = ToolContract(
    name="natal_chart",
    description=TOOL_NATAL_CHART_DESCRIPTION,
    input=NatalChartInput,
    output=natal_chart_view(),
    output_description="八字与紫微本命盘事实。",
)

TOOL_NATAL_LIUPAN = ToolContract(
    name="natal_liupan",
    description=TOOL_NATAL_LIUPAN_DESCRIPTION,
    input=NatalLiupanInput,
    output=natal_liupan_view(),
    output_description="八字与紫微流盘事实。",
)

TOOL_NATAL_BOND = ToolContract(
    name="natal_bond",
    description=TOOL_NATAL_BOND_DESCRIPTION,
    input=NatalBondInput,
    output=natal_bond_view(),
    output_description="八字与紫微合盘事实。",
)

NATAL_FACT_TOOLS = (TOOL_NATAL_CHART, TOOL_NATAL_LIUPAN, TOOL_NATAL_BOND)


# ── natal_report_pack ──
TOOL_NATAL_REPORT_PACK_DESCRIPTION = (
    "schema 合法出生主体 + liu_nian 窗口 + 人生问题 → 命书报告包。"
    "返回完整本命盘、唯一用神裁决、八字与紫微本命断语、逐年流年断语、"
    "按主题索引的证据和结构化降级状态。只聚合确定性结果，不生成综合结论；"
    "主题合参、冲突表述与现实建议由调用方按报告契约完成。"
)


class NatalReportPackInput(BaseModel):
    """One deterministic report pack request."""

    model_config = ConfigDict(extra="forbid")
    subject: NatalSubjectInput = Field(description="已考时归一化的出生主体。")
    window: FlowWindow = Field(description="统一流年时间窗口；scope 必须为 liu_nian。")
    life_topics: LifeTopicList = Field(description="命书需要覆盖的人生问题域。")

    @model_validator(mode="after")
    def _require_annual_scope(self) -> "NatalReportPackInput":
        if self.window.scope != "liu_nian":
            raise ValueError("natal_report_pack 只支持 window.scope=liu_nian")
        return self


class ReportDegradation(BaseModel):
    """A machine-readable reason why report confidence is reduced."""

    model_config = ConfigDict(extra="forbid")
    code: Literal[
        "YONGSHEN_NOT_RESOLVED",
        "ANNUAL_YEAR_FAILED",
        "TOPIC_NO_ASSERTIONS",
        "AGE_SCOPE_FILTERED",
    ] = Field(description="降级原因闭集。")
    detail: str = Field(description="降级范围或原因说明。")


class ReportYearEvidence(BaseModel):
    """Annual assertion IDs for one report topic and year."""

    model_config = ConfigDict(extra="forbid")
    year: int = Field(description="流年年号。")
    bazi_assertion_ids: list[str] = Field(default_factory=list, description="八字流年断语 ID。")
    ziwei_assertion_ids: list[str] = Field(default_factory=list, description="紫微流年断语 ID。")
    error_code: Literal["ENGINE_UNAVAILABLE"] | None = Field(
        default=None,
        description="流年计算失败码；成功年为空。",
    )


class ReportTopicEvidence(BaseModel):
    """Stable evidence index for one requested life topic."""

    model_config = ConfigDict(extra="forbid")
    topic: LifeTopic = Field(description="人生问题域。")
    natal_bazi_assertion_ids: list[str] = Field(
        default_factory=list,
        description="八字本命断语 ID。",
    )
    natal_ziwei_assertion_ids: list[str] = Field(
        default_factory=list,
        description="紫微本命断语 ID。",
    )
    annual: list[ReportYearEvidence] = Field(
        default_factory=list,
        description="逐年流年证据索引。",
    )


def _merge_report_definitions(*schemas: dict[str, Any]) -> dict[str, Any]:
    """Merge public $defs; identical shared definitions may appear once."""
    definitions: dict[str, Any] = {}
    for schema in schemas:
        for name, definition in schema.get("$defs", {}).items():
            existing = definitions.get(name)
            if existing is not None and existing != definition:
                raise ValueError(f"conflicting report schema definition: {name}")
            definitions[name] = copy.deepcopy(definition)
    return definitions


def _report_envelope_definition(schema: dict[str, Any], description: str) -> dict[str, Any]:
    """Lift a model root into a report $def while sharing its named $defs."""
    definition = copy.deepcopy(schema)
    definition.pop("$defs", None)
    definition.pop("title", None)
    definition["description"] = description
    return definition


@lru_cache(maxsize=1)
def _natal_report_pack_output_schema() -> dict[str, Any]:
    chart_schema = natal_chart_view().published_schema
    yongshen_schema = SelectedYongShen.model_json_schema()
    natal_schema = NatalQueryOutput.model_json_schema()
    annual_schema = LiunianQueryOutput.model_json_schema()
    degradation_schema = ReportDegradation.model_json_schema()
    topic_schema = ReportTopicEvidence.model_json_schema()
    definitions = _merge_report_definitions(
        chart_schema,
        yongshen_schema,
        natal_schema,
        annual_schema,
        topic_schema,
        degradation_schema,
    )
    return {
        "type": "object",
        "additionalProperties": False,
        "description": TOOL_NATAL_REPORT_PACK_DESCRIPTION,
        "required": [
            "natal_chart_digest",
            "chart",
            "yongshen",
            "natal",
            "years",
            "evidence_index",
            "degradations",
        ],
        "properties": {
            "natal_chart_digest": {
                "type": "string",
                "pattern": "^[a-f0-9]{64}$",
                "description": "完整本命盘 SHA-256 摘要。",
            },
            "chart": {
                "description": "八字与紫微完整本命盘事实。",
                "$ref": "#/$defs/NatalChartOutput",
            },
            "yongshen": {
                "description": "唯一用神裁决结果。",
                "$ref": "#/$defs/SelectedYongShen",
            },
            "natal": {
                "description": "请求主题的八字与紫微本命断语。",
                "$ref": "#/$defs/NatalQueryOutput",
            },
            "years": {
                "type": "array",
                "description": "请求主题的逐年八字与紫微流年断语。",
                "items": {"$ref": "#/$defs/LiunianYearResult"},
            },
            "evidence_index": {
                "type": "array",
                "description": "按请求主题组织的本命与流年断语 ID 索引。",
                "items": {"$ref": "#/$defs/ReportTopicEvidence"},
            },
            "degradations": {
                "type": "array",
                "description": "用神、流年或主题证据不足时的结构化降级状态。",
                "items": {"$ref": "#/$defs/ReportDegradation"},
            },
        },
        "$defs": {
            **definitions,
            "NatalChartOutput": _report_envelope_definition(
                chart_schema,
                "八字与紫微完整本命盘事实。",
            ),
            "SelectedYongShen": _report_envelope_definition(
                yongshen_schema,
                "唯一用神裁决结果。",
            ),
            "NatalQueryOutput": _report_envelope_definition(
                natal_schema,
                "请求主题的八字与紫微本命断语。",
            ),
            "LiunianYearResult": copy.deepcopy(
                annual_schema["properties"]["years"]["items"],
            ),
            "ReportTopicEvidence": _report_envelope_definition(
                topic_schema,
                "按主题组织的证据索引。",
            ),
            "ReportDegradation": _report_envelope_definition(
                degradation_schema,
                "结构化降级状态。",
            ),
        },
    }


TOOL_NATAL_REPORT_PACK = ToolContract(
    name="natal_report_pack",
    description=TOOL_NATAL_REPORT_PACK_DESCRIPTION,
    input=NatalReportPackInput,
    output=JSONSchemaContract(
        _natal_report_pack_output_schema,
        schema_name="natal_report_pack.output",
    ),
    output_description="命书报告包：盘面、用神、断语、证据索引与降级状态。",
)


NATAL_TOOLS = (
    TOOL_BAZI_YONGSHEN,
    TOOL_NATAL_QUERY,
    TOOL_LIUNIAN_QUERY,
    TOOL_NATAL_REPORT_PACK,
)
