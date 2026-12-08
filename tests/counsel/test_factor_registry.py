import csv

from counsel.domain.natal.duanyu.factor_closure import (
    required_flow_factors,
    required_natal_factors,
)
from counsel.domain.natal.duanyu.rule_loader import load_rule_tables
from counsel.natal.tools.assertion_store import _load_index
from counsel.natal.tools.factor_constants import load_constants
from counsel.natal.tools.factor_tables import load_factor_rows, load_liunian_rows

ASSERTIONS_PATH = "counsel/natal/tools/assertions/assertions.csv"


def test_every_assertion_rule_is_registered():
    domain = load_constants()["命理域"]
    registered = set(domain["本命规则"]) | set(domain["流年规则"])
    with open(ASSERTIONS_PATH, encoding="utf-8-sig", newline="") as fh:
        pairs = {(row["side"], row["rule"]) for row in csv.DictReader(fh)}
    unknown = sorted(f"{side}/{rule}" for side, rule in pairs if rule not in registered)
    assert unknown == []


def test_registered_natal_rules_have_no_dead_factor():
    domain = load_constants()["命理域"]
    registered = set(domain["本命规则"])
    tables = [table for (side, rule), table in _load_index().items() if rule in registered]
    required = required_natal_factors(tables)
    assert required == {row["因子"] for row in load_factor_rows()}


def test_registered_flow_rules_have_no_dead_factor():
    domain = load_constants()["命理域"]
    registered = set(domain["流年规则"])
    tables = [table for (side, rule), table in _load_index().items() if rule in registered]
    required = required_flow_factors(tables)
    assert required == {row["因子"] for row in load_liunian_rows()}


def test_previously_unreachable_bazi_domains_are_routed():
    routes = load_constants()["命理域"]
    assert "婚姻稳定性" in routes["本命规则"]
    assert "婚姻稳定性" in routes["八字专属域"]
    assert "职业形态" in routes["本命规则"]
    assert "职业形态" in routes["八字专属域"]
    assert load_rule_tables("婚姻稳定性")["bazi"]
    assert load_rule_tables("职业形态")["bazi"]
