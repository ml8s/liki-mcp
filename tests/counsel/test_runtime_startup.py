"""Fail startup when cached tables violate their snapshot contracts."""

from counsel.counsel_mcp import _prewarm_caches
from counsel.divination.tools.qimen_interpretations import load_interpretation_index


def test_qimen_interpretation_index_is_loadable():
    index = load_interpretation_index()
    assert index


def test_prewarm_loads_all_table_backed_tools():
    _prewarm_caches()
