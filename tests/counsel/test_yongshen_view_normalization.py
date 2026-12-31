"""Yongshen resolver must normalize MingliGo REST aliases before policy evaluation."""

from counsel.natal.tools.yongshen import resolve_yongshen


def test_yongshen_normalizes_mingligo_tiaohou_and_geju_aliases():
    chart = {
        "yong_shen_qu_fa": {
            "fu_yi": {
                "qiang_ruo": "身弱",
                "yong": "水",
                "xi": "木",
                "ji": "金",
                "wuxing_count": {"水": 1, "木": 1, "金": 2},
            },
            "tiao_hou": {
                "zhu_yong": "水",
                "fu_yong": "木",
                "season": "夏",
                "zhu": {
                    "gan": "癸",
                    "transparent": False,
                    "hidden": False,
                    "occurrences": [],
                },
                "fu": {
                    "gan": "甲",
                    "transparent": True,
                    "hidden": False,
                    "occurrences": [{"zhu": "day", "zhi": "子", "gan": "甲"}],
                },
            },
            "ge_ju": {
                "ge_ju": "正官格",
                "ge_ju_shen_shi_shen": "正官",
                "ge_ju_shen_source": "中气",
            },
        },
        "wang_shuai": {"wuxing": []},
        "pillars": {},
        "guan_xi": {"pei_ou_gong": "test"},
        "shen_sha": {"ri_zhi_xiang": "test"},
    }

    result = resolve_yongshen(chart)
    support = {
        item["source"]: item
        for item in result["support_items"]
    }

    assert support["tiao_hou"]["primary_wuxing"] == "水"
    assert support["tiao_hou"]["secondary_wuxing"] == "木"
    assert support["tiao_hou"]["primary_present"] is False
    assert support["tiao_hou"]["secondary_present"] is True
    assert support["ge_ju"]["pattern_god_ten_god"] == "正官"
    assert support["ge_ju"]["pattern_god_source"] == "main_qi"
