"""Registry layer for the complete, auditable factor universe.

`factor_sources.csv` answers "which implemented factors are allowed?".
`factor_ontology.csv` answers the broader question: which engine facts exist,
which are already factorized, and which are still planned?  Planned rows never
enter factor evaluation or assertions.
"""

import csv
import os

from counsel.natal.tools.errors import FactorTableError

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
FACTOR_ONTOLOGY_PATH = os.path.join(TOOLS_DIR, "factors", "factor_ontology.csv")
VALID_LAYERS = frozenset({"natal", "liunian"})
VALID_SHUSHI = frozenset({"bazi", "ziwei"})
VALID_COVERAGE = frozenset({"implemented", "planned"})
VALID_BASIS_KINDS = frozenset({"classic", "engine_fact", "school_disclosed"})
REQUIRED_COLUMNS = frozenset({
    "layer", "shushi", "family", "symbol", "engine_ref", "factor_id",
    "coverage_status", "basis_kind", "basis_source", "basis_quote",
    "review_status", "review_note",
})

_ONTOLOGY_CACHE: list[dict[str, str]] | None = None


def load_factor_ontology(path: str = FACTOR_ONTOLOGY_PATH) -> list[dict[str, str]]:
    """Load and validate the fail-closed factor-universe registry."""
    global _ONTOLOGY_CACHE
    cache_key = os.path.abspath(path)
    if _ONTOLOGY_CACHE is not None and cache_key == os.path.abspath(FACTOR_ONTOLOGY_PATH):
        return _ONTOLOGY_CACHE

    rows: list[dict[str, str]] = []
    seen: set[tuple[str, str, str]] = set()
    factor_rows: dict[str, dict[str, str]] = {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        columns = set(reader.fieldnames or ())
        missing = sorted(REQUIRED_COLUMNS - columns)
        if missing:
            raise FactorTableError(f"{path}: 因子全集缺少字段: {','.join(missing)}")
        for number, original in enumerate(reader, 2):
            row = {key: (value or "").strip() for key, value in original.items()}
            label = f"{path}:{number}"
            for field in ("layer", "shushi", "family", "symbol", "engine_ref", "coverage_status", "basis_kind", "basis_source", "review_status"):
                if not row[field]:
                    raise FactorTableError(f"{label}: {field} 不能为空")
            if row["layer"] not in VALID_LAYERS:
                raise FactorTableError(f"{label}: layer 无效: {row['layer']}")
            if row["shushi"] not in VALID_SHUSHI:
                raise FactorTableError(f"{label}: shushi 无效: {row['shushi']}")
            if row["coverage_status"] not in VALID_COVERAGE:
                raise FactorTableError(f"{label}: coverage_status 无效: {row['coverage_status']}")
            if row["basis_kind"] not in VALID_BASIS_KINDS:
                raise FactorTableError(f"{label}: basis_kind 无效: {row['basis_kind']}")
            if row["review_status"] != "verified":
                raise FactorTableError(f"{label}: 全集登记必须已核依据")
            key = (row["shushi"], row["family"], row["symbol"])
            if key in seen:
                raise FactorTableError(f"{label}: 因子全集重复: {'/'.join(key)}")
            seen.add(key)
            if row["basis_kind"] == "classic":
                if "·" not in row["basis_source"] or not row["basis_quote"]:
                    raise FactorTableError(f"{label}: classic 必须到篇名并保留原文")
            elif row["basis_kind"] == "engine_fact":
                if not row["engine_ref"] or not row["basis_quote"]:
                    raise FactorTableError(f"{label}: engine_fact 必须有引擎出处与事实说明")
            elif not row["review_note"]:
                raise FactorTableError(f"{label}: school_disclosed 必须披露组合口径")
            if row["coverage_status"] == "implemented":
                if not row["factor_id"]:
                    raise FactorTableError(f"{label}: implemented 因子缺少 factor_id")
                prior = factor_rows.setdefault(row["factor_id"], row)
                if prior is not row:
                    raise FactorTableError(f"{label}: factor_id 重复登记: {row['factor_id']}")
            elif row["factor_id"]:
                raise FactorTableError(f"{label}: planned 因子不能占用 factor_id")
            if row["basis_kind"] in {"classic_pending", "heuristic_pending"}:
                raise FactorTableError(f"{label}: 全集禁止 pending 依据")
            rows.append(row)

    if cache_key == os.path.abspath(FACTOR_ONTOLOGY_PATH):
        _ONTOLOGY_CACHE = rows
    return rows


def validate_factor_ontology_closure(
    sources: dict[tuple[str, str], dict[str, str]],
    ontology: list[dict[str, str]] | None = None,
) -> None:
    """Require a bidirectional closure between implemented facts and factors."""
    ontology = ontology if ontology is not None else load_factor_ontology()
    implemented = {row["factor_id"]: row for row in ontology if row["coverage_status"] == "implemented"}
    source_ids = {factor_id for _scope, factor_id in sources}
    missing = sorted(source_ids - set(implemented))
    extra = sorted(set(implemented) - source_ids)
    if missing:
        raise FactorTableError(f"因子缺全集登记: {','.join(missing)}")
    if extra:
        raise FactorTableError(f"全集死定义: {','.join(extra)}")
    for (scope, factor_id), source in sources.items():
        row = implemented[factor_id]
        if row["layer"] != scope or row["shushi"] != source["shushi"]:
            raise FactorTableError(f"{factor_id}: 全集 layer/shushi 与因子源不一致")
        for field in ("basis_kind", "basis_source", "basis_quote", "review_status", "review_note"):
            if row[field] != source[field]:
                raise FactorTableError(f"{factor_id}: 全集 {field} 与因子源不一致")
