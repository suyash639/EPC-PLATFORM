"""Risk rule library fires on Appendix B (design §7)."""


def test_expected_rules_fire(reg):
    codes = {r.rule_code for r in reg.risks}
    assert {"R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09", "R10", "R11", "R13"} <= codes
    assert "R12" not in codes and "R14" not in codes          # clean sample: nothing blocked / unapplied


def test_r02_routes_to_legal_without_concluding(reg):
    r = next(r for r in reg.risks if r.rule_code == "R02")
    assert r.severity == "critical" and r.requires_role == "legal"
    assert set(r.clauses) == {"SCC 12.3", "SCC 12.1", "SCC 26.1"}
    assert "does not decide" in r.rationale


def test_sorted_by_severity(reg):
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    sev = [order[r.severity] for r in reg.risks]
    assert sev == sorted(sev)


def test_every_risk_explains_itself(reg):
    for r in reg.risks:
        assert r.why_severity and r.rationale and r.clauses and r.route_to
