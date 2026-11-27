from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from experiments import CUSTOM, LESSONS


@pytest.mark.parametrize("experiment", LESSONS)
def test_experiment_renders(experiment):
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20)
    app.run()
    assert not app.exception
    app.selectbox(key="experiment").set_value(experiment).run()
    assert not app.exception
    assert app.get("plotly_chart") or app.get("component_instance")
    if experiment == CUSTOM:
        next(button for button in app.button if button.label == "Run sequence").click().run()
        assert not app.exception


def test_scrubber_and_resonance():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20).run()
    app.slider(key="time_cursor").set_value(.02).run()
    assert not app.exception
    assert app.session_state["cursor"] == 10
    next(button for button in app.button if button.label == "Step").click().run()
    assert not app.exception
    assert app.session_state["cursor"] == 11
    next(button for button in app.button if button.label == "Set resonance").click().run()
    assert not app.exception
    assert next(m for m in app.metric if m.label == "Detuning Δ (MHz)").value == "0.000"

