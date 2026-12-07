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
    assert not approve.disabled
    approve.click().run()
    assert not at.exception
    assert at.session_state["reg"].obligation("OBL-SCC12.3-02").review.status == "approved"
