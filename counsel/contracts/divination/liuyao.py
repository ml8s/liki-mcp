"""Liuyao-only divination contracts."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from counsel.contracts.common import EventContext
from counsel.contracts.divination.common import DivinationConflict
from counsel.contracts.schema import RFC3339FixedOffsetDateTime, ToolContract

LIUYAO_YONGSHEN_NAMES = ["父母", "兄弟", "官鬼", "妻财", "子孙", "世爻", "应爻"]


class LiuyaoCastingRoundsItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    position: Annotated[int, Field(ge=1, le=6, description="铜钱记录爻位。")]
    coins: Annotated[list[Literal["正", "反"]], Field(min_length=3, max_length=3, description="三枚铜钱正反面。")]
    yao_value: Annotated[int, Field(ge=6, le=9, description="本爻爻值。")]
    yao_label: Literal["老阴", "少阳", "少阴", "老阳"] = Field(description="爻值名称。")
    is_dong_yao: bool = Field(description="是否动爻。")


DongYaoPositions = Annotated[
    list[Annotated[int, Field(ge=1, le=6)]],
    Field(min_length=0, max_length=6),
]

class LiuyaoCoinConvention(BaseModel):
    """MingliGo's canonical fixed coin scoring convention."""

    model_config = ConfigDict(extra="forbid")
    heads: Literal[3] = Field(serialization_alias="正", validation_alias="正", description="正面记 3。")
    tails: Literal[2] = Field(serialization_alias="反", validation_alias="反", description="反面记 2。")


class LiuyaoCoinsCastingRecord(BaseModel):
    """Canonical MingliGo coins casting record."""

    model_config = ConfigDict(extra="forbid")
    fang_shi: Literal["coins"] = Field(description="起卦方式。")
    yao_xu: Literal["bottom_up"] = Field(description="爻序。")
    tong_qian_yue_ding: LiuyaoCoinConvention | None = Field(
        default=None,
        description="铜钱记分约定。",
    )
    tong_qian_ji_lu: list[LiuyaoCastingRoundsItem] = Field(description="六组铜钱记录。")
    yao_zhi: Annotated[list[Annotated[int, Field(ge=6, le=9)]], Field(min_length=6, max_length=6)] = Field(description="六个爻值。")
    dong_yao: DongYaoPositions = Field(description="动爻位置列表，1-6。")


class LiuyaoYaosCastingRecord(BaseModel):
    """Canonical MingliGo direct line-value casting record."""

    model_config = ConfigDict(extra="forbid")
    fang_shi: Literal["yaos"] = Field(description="起卦方式。")
    yao_xu: Literal["bottom_up"] = Field(description="爻序。")
    yao_zhi: Annotated[list[Annotated[int, Field(ge=6, le=9)]], Field(min_length=6, max_length=6)] = Field(description="六个爻值。")
    dong_yao: DongYaoPositions = Field(description="动爻位置列表，1-6。")


LiuyaoCastingRecord = LiuyaoCoinsCastingRecord | LiuyaoYaosCastingRecord


class LiuyaoQiguaContext(BaseModel):
    """Canonical immutable qigua context bound at casting time."""

    model_config = ConfigDict(extra="forbid")
    shi_jian: Annotated[
        RFC3339FixedOffsetDateTime,
        Field(description="起卦地标准时间 RFC3339（无 DST）。"),
    ]
    jing_du: Annotated[float, Field(ge=-180, le=180)] = Field(
        description="起卦地经度（-180..180）。",
    )
    qu_yong: Literal["父母", "兄弟", "官鬼", "妻财", "子孙", "世爻", "应爻"] = Field(
        description="起卦时解析出的取用；chart/ask 唯一取用依据。",
    )


class LiuyaoQiguaEvent(BaseModel):
    """Canonical immutable qigua event shared by chart and ask."""

    model_config = ConfigDict(extra="forbid")
    qi_gua_ji_lu: LiuyaoCastingRecord = Field(description="一次起卦的完整源事实。")
    qi_gua_qing_jing: LiuyaoQiguaContext = Field(
        description="起卦地标准时间、经度与解析出的用神。",
    )


class LiuyaoAskInput(BaseModel):
    """解读一个已存在的六爻卦象事件所需的输入。"""

    model_config = ConfigDict(extra="forbid")
    event: LiuyaoQiguaEvent = Field(
        description="liuyao_qigua 返回的不可变卦象事件；ask 只读取 qi_gua_ji_lu 与 qi_gua_qing_jing.qu_yong。",
    )


# ── MingliGo liuyao.ChartView (domain-aggregated) ──

class LiuyaoLineXiang(BaseModel):
    """Deterministic state of one line (MingliGo LineXiangView)."""

    model_config = ConfigDict(extra="forbid")
    dong: bool = Field(description="本爻是否发动。")
    yue_po: bool = Field(description="是否月破。")
    xun_kong: bool = Field(description="是否旬空。")
    mu_ku: bool = Field(description="是否入墓库。")
    dong_sheng: bool = Field(description="动爻是否生它爻。")
    dong_ke: bool = Field(description="动爻是否克它爻。")
    mu_ku_zhi: str | None = Field(default=None, description="墓库地支。")
    mu_ku_wuxing: str | None = Field(default=None, description="墓库五行。")
    mu_ku_lai_yuan: list[str] = Field(default_factory=list, description="入墓来源。")


class LiuyaoLine(BaseModel):
    """One projected line and its deterministic derived states (LineView)."""

    model_config = ConfigDict(extra="forbid")
    yao_wei: Annotated[int, Field(ge=0, le=6, description="爻位。")]
    yao_zhi: Annotated[int, Field(ge=0, le=9)] = Field(description="爻值。")
    gan_zhi: str = Field(min_length=0, description="该爻干支。")
    wuxing: str = Field(description="该爻五行。")
    liu_qin: str = Field(description="六亲。")
    liu_shou: str = Field(description="六神。")
    shi_ying: Literal["世", "应", ""] = Field(default="", description="世爻或应爻标记。")
    ri_chen_guan_xi: list[str] | None = Field(default=None, description="与日辰的关系。")
    wang_shuai: str | None = Field(default=None, description="旺衰状态。")
    chang_sheng_yue: str | None = Field(default=None, description="月令长生状态。")
    xiang: LiuyaoLineXiang = Field(description="爻状态。")


class LiuyaoGanZhi(BaseModel):
    """Stem-branch pair used by 日辰/月建."""

    model_config = ConfigDict(extra="forbid")
    gan: str
    zhi: str


class LiuyaoRiChenYueJian(BaseModel):
    """Time-axis facts of the cast."""

    model_config = ConfigDict(extra="forbid")
    ri_chen: LiuyaoGanZhi
    yue_jian: LiuyaoGanZhi
    xun_kong: Annotated[list[str], Field(min_length=2, max_length=2, description="旬空地支。")]


class LiuyaoBenGua(BaseModel):
    """本卦 identity facts."""

    model_config = ConfigDict(extra="forbid")
    gua_ming: str
    gong: str
    gong_wuxing: str
    bian_gua: str | None = None


class LiuyaoFuShenItem(BaseModel):
    """One relative-not-visible (伏神) line."""

    model_config = ConfigDict(extra="forbid")
    id: str | None = None
    yao_wei: int
    liu_qin: str
    zhi: str


class LiuyaoForceEntry(BaseModel):
    """One role in the support/opposition chain."""

    model_config = ConfigDict(extra="forbid")
    role: str
    wuxing: str
    positions: list[Annotated[int, Field(ge=1, le=6)]] = Field(default_factory=list)
    zhi: list[str] = Field(default_factory=list)
    relations: list[str] = Field(default_factory=list)
    states: list[str] = Field(default_factory=list)
    note: str | None = None


class LiuyaoForceChain(BaseModel):
    """Force chain facts not already published by yong_shen."""

    model_config = ConfigDict(extra="forbid")
    id: str | None = None
    yong_wuxing: str
    entries: list[LiuyaoForceEntry]


class LiuyaoYongShenCandidate(BaseModel):
    """Auditable yong-shen candidate."""

    model_config = ConfigDict(extra="forbid")
    id: str | None = None
    yao_wei: Annotated[int, Field(ge=0, le=6)]
    zhi: str
    is_hidden: bool
    xuan_zhong: bool
    li_you: str
    wang_shuai: str | None = None
    yi_ju: list[str] = Field(default_factory=list)


class LiuyaoYongShenView(BaseModel):
    """Yong-shen — the single owner of every 用神 fact."""

    model_config = ConfigDict(extra="forbid")
    gua_ming: str
    yao_wei: Annotated[int, Field(ge=0, le=6)]
    wang_shuai: str
    is_hidden: bool = False
    yue_po: bool = False
    xun_kong: bool = False
    mu_ku: bool = False
    liu_shou: str | None = None
    chang_sheng: str | None = None
    fu_shen: LiuyaoFuShenItem | None = None
    fu_shen_candidates: list[LiuyaoFuShenItem] = Field(default_factory=list)
    liang_chain: LiuyaoForceChain | None = None
    candidates: list[LiuyaoYongShenCandidate] = Field(default_factory=list)


class LiuyaoEvidenceBasis(BaseModel):
    """Structured classic / product provenance embedded in chart facts."""

    model_config = ConfigDict(extra="forbid")
    basis_kind: str
    basis_source: str
    basis_chapter: str | None = None
    basis_quote: str
    review_status: str


class LiuyaoPattern(BaseModel):
    """格局 pattern."""

    model_config = ConfigDict(extra="forbid")
    id: str | None = None
    ge_ju_kind: str
    zi_lei: str
    yao_wei: int
    shi_zhen_ge: bool
    basis: LiuyaoEvidenceBasis | None = None


class LiuyaoHexagramNameFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gua_name: str


class LiuyaoHexagramTextFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gua_ming: str
    gua_ci: str
    yao_ci: list[str]


class LiuyaoSanHeCandidate(BaseModel):
    """三合结构候选（非吉凶结论）。"""

    model_config = ConfigDict(extra="forbid")
    id: str | None = None
    positions: list[Annotated[int, Field(ge=1, le=6)]]
    zhi: list[str]
    wuxing: str
    complete: bool
    moving_count: int
    qualification: str
    line_complete: bool
    day_present: bool
    month_present: bool
    static_count: int
    void_count: int
    break_count: int
    activated: bool
    conclusion_scope: str
    missing: list[str] = Field(default_factory=list)
    targets: list[str] = Field(default_factory=list)
    basis: LiuyaoEvidenceBasis | None = None


class LiuyaoGeJu(BaseModel):
    """格局与三合结构."""

    model_config = ConfigDict(extra="forbid")
    ge_ju_ming_xi: list[LiuyaoPattern] = Field(default_factory=list)
    san_he_candidates: list[LiuyaoSanHeCandidate] = Field(default_factory=list)


class LiuyaoHiddenLine(BaseModel):
    """本宫全量伏神表中的一条。"""

    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1)] | None = None
    position: Annotated[int, Field(ge=1, le=6)]
    liu_qin: str
    gan: str
    zhi: str
    wuxing: str
    flying_position: Annotated[int, Field(ge=1, le=6)]
    flying_liu_qin: str
    flying_gan: str
    flying_zhi: str
    flying_wuxing: str
    fei_fu_relation: str
    xun_kong: bool = False
    yue_po: bool = False
    mu_ku: bool = False
    exit_condition: str | None = None


class LiuyaoFuShen(BaseModel):
    """伏神 facts."""

    model_config = ConfigDict(extra="forbid")
    fu_shen_biao: list[LiuyaoHiddenLine] = Field(default_factory=list)


class LiuyaoAnalysisTimingCandidate(BaseModel):
    """Raw MingliGo timing candidate before policy projection."""

    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1, description="应期候选 ID。")]
    mechanism: str = Field(description="应期机制。")
    position: Annotated[int, Field(ge=0, le=6)] | None = Field(default=None, description="关联爻位。")
    trigger_zhi: str | None = Field(default=None, description="触发地支。")
    window: str | None = Field(default=None, description="时间窗口类型。")
    basis: list[str] = Field(default_factory=list, description="确定性依据。")


class LiuyaoShiQi(BaseModel):
    """应期层。"""

    model_config = ConfigDict(extra="forbid")
    candidates: list[LiuyaoAnalysisTimingCandidate] = Field(default_factory=list)


class LiuyaoMovingRelation(BaseModel):
    """动爻关系。"""

    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1)] | None = None
    position: Annotated[int, Field(ge=1, le=6)]
    relations: list[str]


class LiuyaoMovingTransformation(BaseModel):
    """动变。"""

    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1)] | None = None
    position: Annotated[int, Field(ge=1, le=6)]
    from_zhi: str
    to_zhi: str
    return_relation: str | None = None
    advance_retreat: str | None = None
    changed_void: bool = False
    changed_break: bool = False
    basis: list[str] = Field(default_factory=list)


class LiuyaoDongYaoGuanXi(BaseModel):
    """动爻关系层。"""

    model_config = ConfigDict(extra="forbid")
    guan_xi: list[LiuyaoMovingRelation] = Field(default_factory=list)
    transformations: list[LiuyaoMovingTransformation] = Field(default_factory=list)


class LiuyaoBranchRelationFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1)] | None = None
    left_position: Annotated[int, Field(ge=1, le=6)]
    right_position: Annotated[int, Field(ge=1, le=6)]
    relations: list[str]
    targets: list[str] = Field(default_factory=list)
    basis: list[str] = Field(default_factory=list)


class LiuyaoDayClashFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1)] | None = None
    position: Annotated[int, Field(ge=1, le=6)]
    kind: str
    basis: list[str] = Field(default_factory=list)
    condition: str | None = None


class LiuyaoZhiGuanXi(BaseModel):
    """地支关系层。"""

    model_config = ConfigDict(extra="forbid")
    guan_xi: list[LiuyaoBranchRelationFact] = Field(default_factory=list)
    day_clashes: list[LiuyaoDayClashFact] = Field(default_factory=list)


class LiuyaoMaoDunXinHao(BaseModel):
    """矛盾信号层。"""

    model_config = ConfigDict(extra="forbid")
    signals: list[DivinationConflict] = Field(default_factory=list)


class LiuyaoTombSchool(BaseModel):
    """Explicit tomb-school convention used by this chart."""

    model_config = ConfigDict(extra="forbid")
    di_zhi: str
    school: str


class LiuyaoFangFaKouJing(BaseModel):
    """Method metadata, isolated from chart facts."""

    model_config = ConfigDict(extra="forbid")
    mu_ku_liu_pai: LiuyaoTombSchool


class LiuyaoChartEvidenceDetail(BaseModel):
    """Classic / product provenance attached to the MingliGo chart."""

    model_config = ConfigDict(extra="forbid")
    basis_kind: str = Field(description="依据类型。")
    basis_source: str = Field(description="依据来源。")
    basis_chapter: str | None = Field(default=None, description="依据章节。")
    basis_quote: str = Field(description="依据原文。")
    review_status: Literal["verified", "disclosed", "review"] = Field(
        description="依据复核状态。",
    )


class LiuyaoChartEvidence(BaseModel):
    """One chart provenance item."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(description="稳定 evidence ID。")
    evidence: LiuyaoChartEvidenceDetail = Field(description="依据内容。")


class LiuyaoGuaCi(BaseModel):
    """卦辞/爻辞."""

    model_config = ConfigDict(extra="forbid")
    gua_ming: str
    gua_ci: str
    yao_ci: list[str]


class LiuyaoChart(BaseModel):
    """Structural Liuyao chart — 按命理域聚合（MingliGo ChartView）。"""

    model_config = ConfigDict(extra="forbid")
    ben_gua: LiuyaoBenGua = Field(description="本卦。")
    liu_yao: Annotated[list[LiuyaoLine], Field(min_length=6, max_length=6, description="本卦六爻。")]
    bian_yao: Annotated[list[LiuyaoLine], Field(max_length=6, description="变卦六爻（仅动变事实）。")]
    ri_chen_yue_jian: LiuyaoRiChenYueJian = Field(description="日辰月建与旬空。")
    yong_shen: LiuyaoYongShenView = Field(description="用神（唯一事实源）。")
    ge_ju: LiuyaoGeJu = Field(description="格局结构。")
    fu_shen: LiuyaoFuShen = Field(description="伏神。")
    shi_qi: LiuyaoShiQi = Field(description="应期。")
    dong_yao_guan_xi: LiuyaoDongYaoGuanXi = Field(description="动爻关系。")
    zhi_guan_xi: LiuyaoZhiGuanXi = Field(description="地支关系。")
    mao_dun_xin_hao: LiuyaoMaoDunXinHao = Field(description="矛盾信号。")
    fang_fa_kou_jing: LiuyaoFangFaKouJing = Field(description="方法口径。")
    evidence: list[LiuyaoChartEvidence] = Field(default_factory=list, description="图表依据。")
    gua_ci: LiuyaoGuaCi | None = Field(default=None, description="卦爻辞。")


# ── judgment-layer evidence facts ──

class LiuyaoYongshenState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    position: Annotated[int, Field(ge=1, le=6)]
    liu_qin: str
    wang_shuai: str
    yue_po: bool = False
    xun_kong: bool = False
    mu_ku: bool = False
    chang_sheng: str | None = None


class LiuyaoLiuShouFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    position: Annotated[int, Field(ge=1, le=6)]
    liu_shou: str


class LiuyaoNameFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gua_name: str


class LiuyaoReferenceOnlyBranchRelation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1)]
    reason: str
    left_position: Annotated[int, Field(ge=1, le=6)]
    right_position: Annotated[int, Field(ge=1, le=6)]
    relations: list[str]
    targets: list[str] = Field(default_factory=list)
    basis: list[str] = Field(default_factory=list)


class LiuyaoReferenceOnlySanHeCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1)]
    reason: str
    positions: list[Annotated[int, Field(ge=1, le=6)]]
    zhi: list[str]
    wuxing: str
    complete: bool
    moving_count: int
    qualification: str
    line_complete: bool
    day_present: bool
    month_present: bool
    static_count: int
    void_count: int
    break_count: int
    activated: bool
    conclusion_scope: str
    missing: list[str] = Field(default_factory=list)
    targets: list[str] = Field(default_factory=list)


LiuyaoReferenceOnlyFact = (
    LiuyaoReferenceOnlyBranchRelation | LiuyaoReferenceOnlySanHeCandidate
)


LiuyaoEvidenceFact = (
    LiuyaoFuShenItem
    | LiuyaoYongshenState
    | LiuyaoForceChain
    | LiuyaoMovingRelation
    | LiuyaoMovingTransformation
    | LiuyaoPattern
    | LiuyaoSanHeCandidate
    | LiuyaoBranchRelationFact
    | LiuyaoDayClashFact
    | LiuyaoHiddenLine
    | LiuyaoHexagramNameFact
    | LiuyaoHexagramTextFact
    | LiuyaoLiuShouFact
)


class LiuyaoEvidenceReference(BaseModel):
    """A judgment-layer reference to a chart fact; fact bodies are not duplicated."""

    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1)] = Field(description="稳定 evidence ID。")
    source_ref: Annotated[str, Field(min_length=1)] = Field(description="事实或结构来源引用。")
    fact: LiuyaoEvidenceFact = Field(description="自包含事实内容。")
    conclusion_scope: str = Field(description="结论边界。")


class LiuyaoEvidence(BaseModel):
    """Curated judgment evidence."""

    model_config = ConfigDict(extra="forbid")
    primary: list[LiuyaoEvidenceReference]
    secondary: list[LiuyaoEvidenceReference]
    reference: list[LiuyaoEvidenceReference]
    conflicts: list[DivinationConflict]


class LiuyaoPolicy(BaseModel):
    """Unified case, evidence, timing, and condition guardrails."""

    model_config = ConfigDict(extra="forbid")
    immutable: Literal[True]
    no_recast_without_new_event: Literal[True]
    may_output: Annotated[list[str], Field(min_length=1)]
    must_cover_conflicts: bool
    forbidden: Annotated[list[str], Field(min_length=0)]
    timing_may_output: Annotated[list[str], Field(min_length=1)]
    timing_forbidden: Annotated[list[str], Field(min_length=0)]
    timing_advice_scope: Literal["traditional_reference_not_professional_advice"]
    must_restore_hidden_conditions: Literal[True]
    forbid_absolute_old_phrases: Literal[True]
    reference_may_not_override_primary: Literal[True]


class LiuyaoConditionCandidate(BaseModel):
    """A condition-restoration candidate evaluated against this case."""

    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1, description="条件候选 ID。")]
    statement: str = Field(description="传统断语原文。")
    restored: str = Field(description="还原后的条件表达。")
    applies: bool = Field(description="该条件候选是否适用。")
    state: Literal["strong", "weak", "conditional", "not_applicable"] = Field(
        description="当前盘面的条件状态。",
    )
    conclusion: str = Field(description="条件满足时的候选结论。")
    requires: list[str] = Field(description="采信前必须复核的条件。")
    forbidden: list[str] = Field(description="禁止的绝对化结论。")
    conclusion_scope: Literal["conditional_rule_restoration_not_absolute_verdict"] = Field(
        description="条件还原候选，不是绝对断语。",
    )


class LiuyaoReadingConditionCandidate(BaseModel):
    """Applied condition candidate published in a Reading."""

    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1, description="条件候选 ID。")]
    statement: str = Field(description="传统断语原文。")
    restored: str = Field(description="还原后的条件表达。")
    state: Literal["strong", "weak", "conditional"] = Field(
        description="当前盘面的条件状态。",
    )
    conclusion: str = Field(description="条件满足时的候选结论。")
    requires: list[str] = Field(description="采信前必须复核的条件。")
    forbidden: list[str] = Field(description="禁止的绝对化结论。")
    conclusion_scope: Literal["conditional_rule_restoration_not_absolute_verdict"] = Field(
        description="条件还原候选，不是绝对断语。",
    )


class LiuyaoTimingCandidate(BaseModel):
    """A projected timing candidate with a stable published ID."""

    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1, description="稳定应期候选 ID。")]
    mechanism: str = Field(description="应期机制。")
    position: int | None = Field(default=None, description="关联爻位。")
    trigger_branch: str | None = Field(default=None, description="触发地支。")
    window: str | None = Field(default=None, description="时间窗口类型。")
    basis: list[str] = Field(default_factory=list, description="引擎依据。")
    horizon: str = Field(description="适用时间尺度。")
    conclusion_scope: Literal["conditional_timing_candidate_not_date"] = Field(description="结论边界。")
    required_check: str = Field(description="采信前必须复核的条件。")


class LiuyaoTimingPlan(BaseModel):
    """Policy-ordered timing candidates; array order is presentation order."""

    model_config = ConfigDict(extra="forbid")
    candidates: list[LiuyaoTimingCandidate]
    boundary: Literal["传统六爻应期候选；不构成医疗、法律、财务或其他专业建议。"]


class LiuyaoSafetyAdvisory(BaseModel):
    """Safety advisory returned by this tool."""

    model_config = ConfigDict(extra="forbid")
    status: Literal["allow", "advisory"] = Field(description="安全提示级别。")
    category: str | None = Field(default=None, description="风险类别。")
    support_first: bool = Field(default=False, description="是否优先提供支持资源。")
    message: str = Field(default="", description="安全提示内容。")
    guidance: str = Field(default="", description="处理指引。")


class LiuyaoCase(BaseModel):
    model_config = ConfigDict(extra="forbid", title="六爻 immutable case 契约", json_schema_extra={"$id": "liki:liuyao-case"})
    qi_gua: LiuyaoQiguaEvent = Field(
        description="Canonical immutable qigua event shared by chart and ask.",
    )
    chart: LiuyaoChart = Field(
        description="Structural Liuyao chart, including judgment-layer analysis.",
    )
    evidence: LiuyaoEvidence = Field(
        description="Evidence returned by this tool.",
    )
    policy: LiuyaoPolicy = Field(
        description="Policy returned by this tool.",
    )
    technique: Literal["liuyao"] = Field(
        description="Divination technique.",
    )
    timing_plan: LiuyaoTimingPlan = Field(
        description="Policy-ordered timing candidates.",
    )
    condition_candidates: list[LiuyaoConditionCandidate] = Field(
        description="Condition-restoration candidates evaluated for this case.",
    )
    safety_advisory: LiuyaoSafetyAdvisory = Field(
        description="Safety advisory returned by this tool.",
    )


# ── qimen ask inputs ──

class LiuyaoReadingEvidence(BaseModel):
    """Self-contained evidence returned with a Liuyao reading."""

    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(min_length=1, description="稳定 evidence ID。")]
    source_kind: Literal[
        "chart", "analysis",
    ] = Field(description="证据来源类别。")
    layer: Literal["primary", "secondary", "reference"] = Field(description="证据层级。")
    fact: LiuyaoEvidenceFact = Field(description="自包含事实内容。")


class LiuyaoInterpretation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: Annotated[str, Field(min_length=4, max_length=160, description="一句话解读。")]
    verdict: Annotated[str, Field(min_length=8, description="条件性判断。")]
    action: Annotated[str, Field(min_length=4, description="建议动作或核查点。")]
    boundary: Annotated[str, Field(min_length=8, description="解读边界。")]
    disclaimer: Annotated[str, Field(min_length=8, description="结果边界声明。")]


class LiuyaoAskOutput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        title="六爻问测解读契约",
        json_schema_extra={
            "$id": "liki:liuyao-reading",
            "description": "六爻问测返回的受控 Reading。",
        },
    )
    """六爻问测返回的受控 Reading。"""

    technique: Literal["liuyao"] = Field(description="占测技术。")
    evidence: list[LiuyaoReadingEvidence] = Field(min_length=1, description="解读依据。")
    timing_candidates: list[LiuyaoTimingCandidate] = Field(description="应期候选。")
    condition_candidates: list[LiuyaoReadingConditionCandidate] = Field(description="条件还原候选。")
    interpretation: LiuyaoInterpretation = Field(description="结构化解读结论。")
    safety_advisory: LiuyaoSafetyAdvisory = Field(description="安全提示。")


TOOL_LIUYAO_ASK = ToolContract(
    name="liuyao_ask",
    description="解读一个已存在的六爻卦象事件。必须传入 liuyao_qigua 返回的完整 qi_gua；ask 只读取 qi_gua_ji_lu 与 qi_gua_qing_jing.qu_yong，不接触 question/topic。返回基于用神的证据、应期候选与受控解读，由调用方结合用户问题做领域化解释。本方法不创建新卦。需要时空方位决策时改用 qimen_ask。",
    input=LiuyaoAskInput,
    output=LiuyaoAskOutput,
    annotations={"readOnlyHint": True, "idempotentHint": True},
)


# ── qigua input projection ──


class LiuyaoAutoOrigin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fang_shi: Literal["auto"] = Field(description="线上安全随机起卦；同一事项不得自动重试。")


class LiuyaoCoinsOrigin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fang_shi: Literal["coins"] = Field(description="用户手动摇币。")
    tong_qian_ji_lu: Annotated[
        list[list[Literal["正", "反"]]],
        Field(min_length=6, max_length=6, description="六组铜钱记录，初爻至上爻；每组三枚。"),
    ] = Field(description="用户原始铜钱记录。")


class LiuyaoYaosOrigin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fang_shi: Literal["yaos"] = Field(description="用户已有爻值。")
    yao_zhi: Annotated[
        list[Annotated[int, Field(ge=6, le=9)]],
        Field(min_length=6, max_length=6, description="六个爻值，初爻至上爻。"),
    ] = Field(description="用户提供的爻值。")


LiuyaoOrigin = LiuyaoAutoOrigin | LiuyaoCoinsOrigin | LiuyaoYaosOrigin


class LiuyaoMatterFocus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["matter"] = Field(description="焦点类型：普通事象。")
    matter: Literal[
        "self", "other", "parents", "children", "siblings", "wealth", "career",
        "study", "health", "legal", "home", "travel", "lost_item", "general",
        "family", "competition",
    ] = Field(description="普通事象。")


class LiuyaoRelationshipFocus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["matter"] = Field(description="焦点类型：关系事象。")
    matter: Literal["relationship"] = Field(description="关系事象。")
    perspective: Literal["male", "female"] = Field(description="视角性别。")


class LiuyaoExplicitFocus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["qu_yong"] = Field(description="焦点类型：显式用神。")
    qu_yong: Literal["父母", "兄弟", "官鬼", "妻财", "子孙", "世爻", "应爻"] = Field(description="显式用神。")


LiuyaoFocus = LiuyaoMatterFocus | LiuyaoRelationshipFocus | LiuyaoExplicitFocus


class LiuyaoQiguaInput(BaseModel):
    """Unified event creation input; output is the immutable event consumed by ask."""

    model_config = ConfigDict(extra="forbid")
    origin: LiuyaoOrigin = Field(description="起卦来源。")
    context: EventContext = Field(description="起卦时间与地点。")
    focus: LiuyaoFocus = Field(description="问测焦点；后端解析为唯一取用。")


class LiuyaoQiguaOutput(BaseModel):
    """Canonical immutable qigua event plus digest for client-side reuse."""

    model_config = ConfigDict(extra="forbid")
    event: LiuyaoQiguaEvent = Field(description="不可变卦象事件。")
    event_digest: str = Field(description="canonical event 稳定摘要。")


TOOL_LIUYAO_QIGUA_DESCRIPTION = (
    "创建或归一化六爻 canonical 事件；支持 auto、coins、yaos。"
    "auto 由服务端安全随机起卦且不可自动重试；手动输入原样归一化。"
    "返回 qi_gua 后用 liuyao_ask 解读；同一事项不得重新起卦。"
)

TOOL_LIUYAO_QIGUA = ToolContract(
    name="liuyao_qigua",
    description=TOOL_LIUYAO_QIGUA_DESCRIPTION,
    input=LiuyaoQiguaInput,
    output=LiuyaoQiguaOutput,
    output_description="canonical 不可变卦象事件。",
    annotations={"readOnlyHint": False, "idempotentHint": False},
)
