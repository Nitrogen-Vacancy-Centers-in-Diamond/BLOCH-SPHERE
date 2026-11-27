from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from app import FREE, INITIAL, MODES, PULSE, RABI, program
from physics.model import evolve, prepare

APP = Path(__file__).resolve().parents[1] / "app.py"


@pytest.mark.parametrize("mode", MODES)
def test_dashboard_modes(mode):
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    app.segmented_control(key="mode").set_value(mode).run()
    assert not app.exception
    assert app.get("component_instance")
    assert app.slider(key="amplitude").disabled == (mode in (INITIAL, FREE))
    assert next(button for button in app.button if button.label == "Play").disabled == (mode == INITIAL)


def test_tuning_and_pulse_playback():
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    app.number_input(key="frequency").set_value(2810.).run()
    assert app.slider(key="detuning").value == 4.
    app.slider(key="detuning").set_value(3.).run()
    assert app.number_input(key="frequency").value == 2811.
    next(button for button in app.button if button.label == "Set to Resonance").click().run()
    assert app.slider(key="detuning").value == 0.
    assert app.number_input(key="frequency").value == 2814.
    app.segmented_control(key="mode").set_value(PULSE).run()
    next(button for button in app.button if button.label == "π pulse").click().run()
    assert app.number_input(key="pulse_duration").value == pytest.approx(.126269, abs=1e-6)
    app.slider(key="time_cursor").set_value(.25).run()
    assert not app.exception
    assert any("Microwave OFF" in caption.value for caption in app.caption)
    assert "free" in app.latex[0].value
    next(button for button in app.button if button.label == "Restart").click().run()
    assert app.slider(key="time_cursor").value == 0.
    assert any("Microwave ON" in caption.value for caption in app.caption)


def test_single_pulse_switches_to_free_without_state_jump():
    stages = program(PULSE, .5, .06313, .2, 0, 2812., True)
    initial = prepare(np.pi/2, np.pi/2)
    combined = evolve(stages, initial, 2814., 2812.)
    drive_only = evolve(stages[:1], initial, 2814., 2812.)
    boundary = np.flatnonzero(combined.stage_ids == 1)[0]
    assert combined.times[boundary] == pytest.approx(.06313)
    np.testing.assert_allclose(combined.states[boundary], drive_only.states[-1], atol=1e-8)
    assert not program(RABI, .5, .06313, 0., 0, 2812., True)[0].driven

