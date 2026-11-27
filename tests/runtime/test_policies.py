from counsel.runtime.policies import FREE_POLICY, PRO_POLICY


import json
from pathlib import Path

from counsel.runtime.policies import authorize_pro_key, pro_api_key


ROOT = Path(__file__).resolve().parents[2]


def test_policies_expose_the_same_current_product_tools():
    assert FREE_POLICY.allowed_tools == PRO_POLICY.allowed_tools


def test_policies_match_the_published_tool_catalog():
    catalog = json.loads((ROOT / "tools/mcp-tool-catalog.json").read_text())
    published = set(catalog["servers"]["counsel"]["tools"])
    assert FREE_POLICY.allowed_tools == published
    assert PRO_POLICY.allowed_tools == published


def test_policy_access_mode():
    assert FREE_POLICY.requires_api_key is False
    assert PRO_POLICY.requires_api_key is True


def test_candidate_is_free_and_present_on_free_surface():
    assert "subject_candidates" in FREE_POLICY.allowed_tools


def test_pro_key_is_fail_closed_and_constant_time_compared(monkeypatch):
    monkeypatch.delenv("COUNSEL_MCP_PRO_API_KEY", raising=False)
    assert pro_api_key() == ""
    assert authorize_pro_key("") is False
    monkeypatch.setenv("COUNSEL_MCP_PRO_API_KEY", "test-key")
    assert authorize_pro_key("test-key") is True
    assert authorize_pro_key("wrong-key") is False
