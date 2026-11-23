"""Counsel's internal Bazi factor projection.

Canonical Bazi facts live in si-zhu, chang-sheng, relations, and named
conclusions. These helpers build only the short-lived operator index; the
projection is never published as another chart contract.
"""


def _stem_ten_god(pillar: dict) -> str:
    for item in pillar.get("shi_shens") or []:
        if item.get("source") in {"gan", "透干"}:
            return item.get("shi_shen") or ""
    return ""


def _main_hidden_ten_god(pillar: dict) -> str:
    for item in pillar.get("shi_shens") or []:
        if item.get("source") in {"main_qi", "本气"}:
            return item.get("shi_shen") or ""
    return ""


def _chang_sheng_lookup(bazi: dict) -> dict[str, str]:
    return {
        item.get("zhi") or item.get("index") or "": item.get("ming") or item.get("stage") or item.get("name") or ""
        for item in bazi.get("chang_sheng") or []
    }


def _pillar_punishments(bazi: dict) -> dict[str, bool]:
    result = {"nian": False, "yue": False, "ri": False, "shi": False}
    for relation in bazi.get("guan_xi",{}).get("he_hui_chong_xing") or []:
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
    ge_ju = bazi.get("yong_shen_qu_fa",{}).get("ge_ju") or {}
    yong_shen_qu_fa = bazi.get("yong_shen_qu_fa") or {}
    guan_sha = yong_shen_qu_fa.get("guan_sha_qu_qing") or {}
    cai_ku = yong_shen_qu_fa.get("cai_ku") or {}
    guan_xi = bazi.get("guan_xi") or {}
    shen_sha = bazi.get("shen_sha") or {}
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
        "spouse_palace_state": guan_xi.get("pei_ou_gong") or _required(guan_xi, "pei_ou_gong"),
        "day_branch_type": shen_sha.get("ri_zhi_xiang") or _required(shen_sha, "ri_zhi_xiang"),
        "year_officer_killing": _stem_ten_god(nian) in {"正官", "七杀"},
    }
