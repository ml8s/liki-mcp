"""Structured source provenance for factor truth tables."""

import csv
import os

from counsel.natal.tools.errors import FactorTableError
from counsel.natal.tools.factor_ontology import validate_factor_ontology_closure

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
FACTOR_SOURCES_PATH = os.path.join(TOOLS_DIR, "factors", "factor_sources.csv")
VALID_SCOPES = frozenset({"natal", "liunian"})
VALID_BASIS_KINDS = frozenset({
    "classic",
    "classic_pending",
    "engine_fact",
    "heuristic_pending",
    "school_disclosed",
})
REQUIRED_COLUMNS = frozenset({
    "scope", "factor_id", "shushi", "basis_kind", "basis_source",
    "basis_quote", "review_status", "review_note",
})

_SOURCE_CACHE: dict[str, dict[tuple[str, str], dict[str, str]]] = {}


def scope_for_factor_path(path: str) -> str:
    """Map a factor long-table path to its provenance scope."""
    name = os.path.basename(path)
    if name == "factors.csv":
        return "natal"
    if name == "factors_liunian.csv":
        return "liunian"
    raise FactorTableError(f"未知因子表 scope: {path}")


def load_factor_sources(path: str = FACTOR_SOURCES_PATH) -> dict[tuple[str, str], dict[str, str]]:
    """Load and validate the factor-source sidecar."""
    cache_key = os.path.abspath(path)
    if cache_key in _SOURCE_CACHE:
        return _SOURCE_CACHE[cache_key]

    sources: dict[tuple[str, str], dict[str, str]] = {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        columns = set(reader.fieldnames or ())
        missing_columns = sorted(REQUIRED_COLUMNS - columns)
        if missing_columns:
            raise FactorTableError(f"{path}: 溯源表缺少字段: {','.join(missing_columns)}")
        for row in reader:
            scope = (row.get("scope") or "").strip()
            factor_id = (row.get("factor_id") or "").strip()
            shushi = (row.get("shushi") or "").strip()
            kind = (row.get("basis_kind") or "").strip()
            source = (row.get("basis_source") or "").strip()
            quote = (row.get("basis_quote") or "").strip()
            review = (row.get("review_status") or "").strip()
            note = (row.get("review_note") or "").strip()
            key = (scope, factor_id)
            if not factor_id:
                raise FactorTableError(f"{path}: factor_id 不能为空")
            if scope not in VALID_SCOPES:
                raise FactorTableError(f"{path}: {factor_id} scope 无效: {scope}")
            if key in sources:
                raise FactorTableError(f"{path}: 因子溯源重复: {scope}/{factor_id}")
            if not shushi:
                raise FactorTableError(f"{path}: {scope}/{factor_id} shushi 不能为空")
            if kind not in VALID_BASIS_KINDS:
                raise FactorTableError(f"{path}: {scope}/{factor_id} basis_kind 无效: {kind}")
            if not source:
                raise FactorTableError(f"{path}: {scope}/{factor_id} basis_source 不能为空")
            if kind == "classic":
                if review != "verified":
                    raise FactorTableError(f"{path}: {scope}/{factor_id} classic 必须已核原文")
                if "·" not in source:
                    raise FactorTableError(f"{path}: {scope}/{factor_id} classic 必须到篇名")
                if not quote:
                    raise FactorTableError(f"{path}: {scope}/{factor_id} classic 缺原文")
            elif kind in ("classic_pending", "heuristic_pending"):
                if review != "pending":
                    raise FactorTableError(f"{path}: {scope}/{factor_id} 待核依据必须标记 pending")
                if not note:
                    raise FactorTableError(f"{path}: {scope}/{factor_id} 待核依据缺说明")
            elif kind == "engine_fact" and review != "verified":
                raise FactorTableError(f"{path}: {scope}/{factor_id} engine_fact 必须 verified")
            elif kind == "school_disclosed" and not note:
                raise FactorTableError(f"{path}: {scope}/{factor_id} 派别依据缺披露")
            sources[key] = {
                "scope": scope,
                "factor_id": factor_id,
                "shushi": shushi,
                "basis_kind": kind,
                "basis_source": source,
                "basis_quote": quote,
                "review_status": review,
                "review_note": note,
            }

    _SOURCE_CACHE[cache_key] = sources
    return sources


def bind_factor_sources(path: str, rows: list[dict]) -> None:
    """Validate full factor/source closure and attach structured provenance."""
    scope = scope_for_factor_path(path)
    sources = load_factor_sources()
    validate_factor_ontology_closure(sources)
    factor_ids = {row["因子"] for row in rows}
    source_ids = {factor_id for source_scope, factor_id in sources if source_scope == scope}
    missing = sorted(factor_ids - source_ids)
    extra = sorted(source_ids - factor_ids)
    if missing:
        raise FactorTableError(f"{path}: 因子缺溯源: {','.join(missing)}")
    if extra:
        raise FactorTableError(f"{path}: 溯源表死定义: {','.join(extra)}")
    for row in rows:
        source = sources[(scope, row["因子"])]
        if source["shushi"] != row["术数"]:
            raise FactorTableError(
                f"{path}: {row['因子']} 溯源术数不一致: {source['shushi']}/{row['术数']}"
            )
        row.update({
            "basis_kind": source["basis_kind"],
            "basis_source": source["basis_source"],
            "basis_quote": source["basis_quote"],
            "basis_review": source["review_status"],
            "basis_note": source["review_note"],
        })


def reject_heuristic_defaults(scope: str, factor_ids: set[str]) -> None:
    """Fail closed before a pending heuristic enters the default assertion path."""
    sources = load_factor_sources()
    unknown = sorted(factor_id for factor_id in factor_ids if (scope, factor_id) not in sources)
    if unknown:
        raise FactorTableError(f"{scope}: 默认断语因子缺溯源: {','.join(unknown)}")
    pending = sorted(
        factor_id for factor_id in factor_ids
        if sources.get((scope, factor_id), {}).get("basis_kind") == "heuristic_pending"
    )
    if pending:
        raise FactorTableError(
            f"{scope}: heuristic_pending 因子不能进入默认断语: {','.join(pending)}"
        )
