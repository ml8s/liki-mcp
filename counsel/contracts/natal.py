"""Natal tool contracts.

本模块是 natal 域工具契约的单一事实源：input/output schema、描述、枚举与
约束全部由此投影。
"""


from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, model_validator

from counsel.contracts.bazi import BaziChart
from counsel.contracts.common import FlowWindow
from counsel.contracts.schema import ToolContract, unique_list
from counsel.contracts.yongshen import SelectedYongShen
from counsel.contracts.ziwei import ZiweiChart, ZiweiDaXianStep


class NatalSubjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    standard_time: Annotated[
        str,
        Field(
            min_length=1,
            json_schema_extra={"format": "date-time"},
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
    include_evidence: bool = Field(
        default=True,
        description="是否返回逐项 basis / evidence；false 可显著减小输出，digest 仍代表完整本命盘。",
    )


class NatalChartOutput(BaseModel):
    """Canonical cross-system natal chart facts; no judgment payload."""

    model_config = ConfigDict(extra="forbid")
    subject: NatalSubjectInput = Field(description="已归一化的出生主体。")
    bazi: BaziChart = Field(description="八字完整盘面事实。")
    ziwei: ZiweiChart = Field(description="紫微完整盘面事实。")
    ziwei_daxian: list[ZiweiDaXianStep] | None = Field(
        default=None,
        description="紫微大限序列事实。",
    )
    natal_chart_digest: Annotated[
        str,
        Field(pattern=r"^[a-f0-9]{64}$", description="本命盘完整事实摘要。"),
    ] = Field(description="本命盘完整事实摘要。")


class NatalLiupanInput(BaseModel):
    """Unified flow-chart selector for year/month/day/hour scopes."""

    model_config = ConfigDict(extra="forbid")
    subject: NatalSubjectInput = Field(description="已归一化的出生主体。")
    window: FlowWindow = Field(description="流盘层级与时间范围。")


class NatalFlowPeriod(BaseModel):
    """One paired Bazi/Ziwei flow period; each side retains its own boundaries."""

    model_config = ConfigDict(extra="forbid")
    index: Annotated[int, Field(ge=0)] = Field(description="从 0 开始的序列序号。")
    bazi: dict[str, Any] = Field(description="八字流盘领域事实。")
    ziwei: dict[str, Any] = Field(description="紫微流盘领域事实。")


class NatalLiupanOutput(BaseModel):
    """Cross-system flow-chart facts; assertions intentionally excluded."""

    model_config = ConfigDict(extra="forbid")
    scope: Literal["liu_nian", "liu_yue", "liu_ri", "liu_shi"] = Field(description="流盘层级。")
    count: Annotated[int, Field(ge=1, le=50)] = Field(description="连续序列数量。")
    resolved_standard_time: str = Field(description="后端解析出的起点标准时间。")
    periods: list[NatalFlowPeriod] = Field(description="逐期八字 / 紫微成对盘面事实。")


class NatalBondOutput(BaseModel):
    """Cross-person chart facts; relationship assertions are intentionally excluded."""

    model_config = ConfigDict(extra="forbid")
    bazi: dict[str, Any] = Field(description="八字合盘领域事实。")
    ziwei: dict[str, Any] = Field(description="紫微合盘领域事实。")


TOOL_NATAL_CHART_DESCRIPTION = (
    "schema 合法的已归一化出生主体 → 八字与紫微完整本命盘事实。"
    "subject 来自用户明确事实或 subject_candidates 候选；多候选须先确认。"
    "本方法只返回确定性盘面事实，不做断语。本命断语用 natal_query。"
    "默认返回逐项依据；include_evidence=false 可取得紧凑盘面投影，输出 digest 仍锁定完整本命盘。"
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
    output=NatalChartOutput,
    output_description="八字与紫微本命盘事实。",
)

TOOL_NATAL_LIUPAN = ToolContract(
    name="natal_liupan",
    description=TOOL_NATAL_LIUPAN_DESCRIPTION,
    input=NatalLiupanInput,
    output=NatalLiupanOutput,
    output_description="八字与紫微流盘事实。",
)

TOOL_NATAL_BOND = ToolContract(
    name="natal_bond",
    description=TOOL_NATAL_BOND_DESCRIPTION,
    input=NatalBondInput,
    output=NatalBondOutput,
    output_description="八字与紫微合盘事实。",
)

NATAL_FACT_TOOLS = (TOOL_NATAL_CHART, TOOL_NATAL_LIUPAN, TOOL_NATAL_BOND)
