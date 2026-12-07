"""UI smoke test with Streamlit's AppTest: the app runs the sample end to end without exceptions."""
from pathlib import Path

import pytest

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def _run_sample():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception
    next(b for b in at.button if "Load sample" in b.label).click().run()
    assert not at.exception
    return at


def test_app_loads_sample_and_renders_all_tabs():
    at = _run_sample()
    reg = at.session_state["reg"]
    assert reg is not None and len(reg.obligations) == 18
    md = " ".join(m.value for m in at.markdown)
    assert "Extraction: **14/14**" in md
    assert any("DEMO MODE" in i.value for i in at.info)


def test_app_approve_flow_and_legal_gate():
    at = _run_sample()
    sel = next(s for s in at.selectbox if s.label == "Review an obligation")
    sel.set_value("OBL-SCC12.3-02").run()
    approve = next(b for b in at.button if "Approve" in b.label and b.key.startswith("ap_"))
    assert approve.disabled                                   # contracts manager cannot approve legal item
    next(s for s in at.selectbox if s.label == "Role").set_value("legal").run()
    approve = next(b for b in at.button if b.key == "ap_OBL-SCC12.3-02")
    assert approve.disabled                     # Phase 6A: the clause does not name the responsible party
    confirm = next(b for b in at.button if b.key == "fe_b_OBL-SCC12.3-02_obligated_party")
    assert confirm.disabled                     # a reason is required before the button works
    next(t for t in at.text_input if t.key == "fe_c_OBL-SCC12.3-02_obligated_party").set_value(
        "Clause is LD for the Contractor's milestone delay; confirmed Contractor").run()
    next(b for b in at.button if b.key == "fe_b_OBL-SCC12.3-02_obligated_party").click().run()
    assert not at.exception
    approve = next(b for b in at.button if b.key == "ap_OBL-SCC12.3-02")
    assert not approve.disabled
    approve.click().run()
    assert not at.exception
    reg = at.session_state["reg"]
    assert reg.obligation("OBL-SCC12.3-02").review.status == "approved"
    assert any(e.action == "confirm_field" and e.target_id == "OBL-SCC12.3-02.obligated_party" for e in reg.audit)


def test_app_role_is_labelled_as_simulation_not_authentication():
    at = _run_sample()
    assert any("not authentication" in w.value for w in at.warning)


def test_app_contradicted_value_has_no_override_control():
    """D53: a contradicted value shows guidance to edit or reject; there is no override box or button."""
    at = _run_sample()
    from epc_engine import review
    reg = at.session_state["reg"]
    p = dict(reg.obligation("OBL-SCC12.1-01").parameters, rate_pct=10, cap_pct=1)
    review.edit(reg, "OBL-SCC12.1-01", "CM", "contracts_manager", {"parameters": p}, "test")
    next(s for s in at.selectbox if s.label == "Review an obligation").set_value("OBL-SCC12.1-01").run()
    assert not at.exception
    assert not any((c.key or "").startswith("fe_x_") for c in at.checkbox)
    assert not any((b.key or "").startswith("fe_b_OBL-SCC12.1-01") for b in at.button)
    assert any("There is no override" in c.value for c in at.caption)
    assert any(t.key == "esrc_OBL-SCC12.1-01" for t in at.text_input)      # edit asks for source evidence
    assert not any(e.action in ("confirm_field", "override_field") for e in reg.audit)