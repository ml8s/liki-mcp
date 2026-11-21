"""Counsel's internal Bazi factor projection.

Canonical Bazi facts live in si-zhu, chang-sheng, relations, and named
conclusions. These helpers build only the short-lived operator index; the
projection is never published as another chart contract.
"""


def _stem_ten_god(pillar: dict) -> str:
    for item in pillar.get("shi_shens") or []:
        if item.get("source") == "gan":
            return item.get("shi_shen") or ""
    return ""


def _main_hidden_ten_god(pillar: dict) -> str:
    for item in pillar.get("shi_shens") or []:
        if item.get("source") == "main_qi":
            return item.get("shi_shen") or ""
    return ""


def _chang_sheng_lookup(bazi: dict) -> dict[str, str]:
    return {
        item.get("index") or "": item.get("stage") or item.get("name") or ""
        for item in bazi.get("structure",{}).get("chang_sheng") or []
    }


def _pillar_punishments(bazi: dict) -> dict[str, bool]:
    result = {"nian": False, "yue": False, "ri": False, "shi": False}
    for relation in bazi.get("relations",{}).get("guan_xi") or []:
        if relation.get("relation_kind") != "liu_xing":
            continue
        for member in relation.get("members") or []:
            pillar = member.get("pillar")
            if pillar in result:
                result[pillar] = True
    return result


def _required(structure: dict, key: str) -> str:
    value = structure.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"mingligo bazi.chart 缺少 structure.{key}（应由引擎产出，契约不允许本地重算）")
    return value


def build_atomic_facts(bazi: dict) -> dict:
    from counsel.natal.tools.factor_constants import load_constants

    constants = load_constants()
    gan_wuxing = constants.get("天干五行") or {}
    pillars = bazi.get("pillars") or {}
    ri = pillars.get("ri") or {}
    nian = pillars.get("nian") or {}
    yue = pillars.get("yue") or {}
    shi = pillars.get("shi") or {}
    chang_sheng = _chang_sheng_lookup(bazi)
    ge_ju = bazi.get("yong_shen_evidence",{}).get("ge_ju") or {}
    conclusions = bazi.get("conclusions") or {}
    guan_sha = conclusions.get("guan_sha") or {}
    cai_ku = conclusions.get("cai_ku") or {}
    structure = bazi.get("structure") or {}
    return {
        "day_master_element": gan_wuxing.get(ri.get("gan") or "", ""),
        "day_master_stem": ri.get("gan") or "",
        "day_branch": ri.get("zhi") or "",
        "month_longevity": chang_sheng.get(yue.get("zhi") or "", ""),
        "year_stem_ten_god": _stem_ten_god(nian),
        "month_main_ten_god": _main_hidden_ten_god(yue),
        "hour_stem_ten_god": _stem_ten_god(shi),
        "pattern_god_transparent": bool(ge_ju.get("ge_shen_tou")),
        "pillar_punishments": _pillar_punishments(bazi),
        "officer_killing_cleaned": bool(guan_sha.get("qu_qing")),
        "wealth_tomb_present": bool(cai_ku.get("xian")),
        "wealth_star_in_tomb": bool(cai_ku.get("xing_ru_ku")),
        "spouse_palace_state": _required(structure, "spouse_palace_state"),
        "day_branch_type": _required(structure, "day_branch_type"),
        "year_officer_killing": _stem_ten_god(nian) in {"正官", "七杀"},
    }
