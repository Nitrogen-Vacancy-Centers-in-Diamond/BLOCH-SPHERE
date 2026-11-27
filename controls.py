"""Streamlit controls for state preparation and pulse programs."""
from dataclasses import asdict
import json

import numpy as np
import pandas as pd
import streamlit as st

from experiments import COMPARE, preset_sequence
from physics.model import SHAPES, Stage, calibration, prepare

PRESETS = {"|0⟩": (0, 0), "|1⟩": (180, 0), "+X": (90, 0), "−X": (90, 180),
           "+Y": (90, 90), "−Y": (90, -90), "Custom": (90, 0)}


def state_control(experiment):
    with st.expander("Initial state", expanded=True):
        if st.session_state.get("state_experiment") != experiment:
            st.session_state.state_experiment = experiment
            set_state("+Y" if experiment in (COMPARE, "Free evolution") else "|0⟩")
        for key in ("theta", "p0", "state_phase"):
            st.session_state[key] = st.session_state[key]
        st.caption("State presets")
        columns = st.columns(3)
        for index, preset in enumerate(list(PRESETS)[:-1]):
            columns[index % 3].button(preset, on_click=set_state, args=(preset,), width="stretch")
        st.button("Custom superposition", on_click=set_state, args=("Custom",), width="stretch")
        mode = st.radio("Preparation", ["Angles", "Populations"], horizontal=True)
        if mode == "Angles":
            theta = st.slider("Polar angle θ (°)", 0, 180, key="theta",
                              on_change=sync_state, args=("theta",))
        else:
            p0 = st.slider("P₀", 0., 1., step=.001, key="p0", on_change=sync_state, args=("p0",))
            theta = np.rad2deg(2*np.arccos(np.sqrt(p0)))
        phase = st.slider("Relative phase φ (°)", -180, 180, key="state_phase")
    return prepare(np.deg2rad(theta), np.deg2rad(phase))


def set_state(preset):
    theta, phase = PRESETS[preset]
    st.session_state.update(theta=theta, state_phase=phase, p0=float(np.cos(np.deg2rad(theta)/2)**2))


def sync_state(source):
    state = st.session_state
    if source == "theta":
        state.p0 = float(np.cos(np.deg2rad(state.theta)/2)**2)
    else:
        state.theta = round(np.rad2deg(2*np.arccos(np.sqrt(state.p0))))


def carrier_control(f0):
    mode = st.radio("Tune by", ["Detuning", "Microwave frequency"], horizontal=True)
    state = st.session_state
    bounds = (max(1., f0-2600), f0+3000)
    if state.get("tune_mode") != mode or state.get("last_f0") != f0:
        last_carrier = (f0-state.get("stored_delta", 2.) if state.get("tune_mode") != "Microwave frequency"
                        else state.get("stored_carrier", 2812.))
        state.tuning_frequency = float(np.clip(last_carrier, *bounds))
        state.tuning_delta = f0-state.tuning_frequency
        state.update(tune_mode=mode, last_f0=f0)

    def resonance():
        st.session_state.tuning_frequency = f0
        st.session_state.tuning_delta = 0.

    st.button("Set resonance", on_click=resonance, width="stretch")
    if mode == "Detuning":
        delta = st.slider("Detuning Δ (MHz)", -3000., 2600., step=.1, key="tuning_delta",
                          value=2. if "tuning_delta" not in st.session_state else None)
        carrier = f0-delta
    else:
        carrier = st.number_input("Microwave frequency (MHz)", min_value=bounds[0],
                                  max_value=bounds[1], step=.1, key="tuning_frequency")
    state.update(stored_carrier=carrier, stored_delta=f0-carrier)
    return carrier


def pulse_duration(label, angle, amplitude, shape, identity):
    calibrated = calibration(angle, amplitude, shape)
    automatic = st.checkbox(f"Calibrate {label.lower()} on resonance", value=True, key=f"auto-{identity}")
    st.caption(f"Resonant duration · {calibrated:.6g} µs" if np.isfinite(calibrated) else
               "A nonzero amplitude is required for pulse calibration.")
    if automatic and np.isfinite(calibrated):
        return calibrated
    return st.number_input(f"{label} duration (µs)", min_value=.00001, max_value=5.,
                           value=.1, step=.01, format="%.5f", key=f"duration-{identity}")


def custom_program(amplitude, frequency):
    st.subheader("Sequence builder")
    mode = st.selectbox("Step frequency column", ["Frequency (MHz)", "Detuning (MHz)"])
    f0 = st.session_state.field_transition
    preset = st.selectbox("Predefined sequence", ["Ramsey", "Hahn echo", "Single pulse"])
    if "custom_source" not in st.session_state or st.button("Load preset"):
        st.session_state.custom_source = [asdict(s) for s in preset_sequence(preset, amplitude, frequency)]
        st.session_state.pop("custom_active", None)
        st.session_state.custom_revision = st.session_state.get("custom_revision", 0) + 1
    uploaded = st.file_uploader("Import sequence JSON", type=["json"])
    if uploaded and st.button("Import configuration"):
        try:
            payload = json.loads(uploaded.getvalue())
            stages = payload["stages"] if isinstance(payload, dict) else payload
            if not 1 <= len(stages) <= 100:
                raise ValueError("Provide 1–100 steps.")
            st.session_state.custom_source = [asdict(Stage(**row)) for row in stages]
            st.session_state.pop("custom_active", None)
            st.session_state.custom_revision += 1
        except (ValueError, TypeError, KeyError) as error:
            st.error(f"Invalid configuration. {error}")
    source = st.session_state.custom_source
    if st.session_state.get("editor_mode") != mode:
        st.session_state.editor_mode = mode
        st.session_state.custom_revision += 1
    records = [{"Order": i+1, "Type": "Pulse" if row["on"] else "Free",
                **row, "frequency": row["frequency"] if mode.startswith("Frequency") else f0-row["frequency"]}
               for i, row in enumerate(source)]
    table = st.data_editor(pd.DataFrame(records), num_rows="dynamic", hide_index=True, width="stretch",
                           key=f"editor-{st.session_state.custom_revision}",
                           column_config={
                               "Order": st.column_config.NumberColumn("Order", min_value=1, step=1, required=True),
                               "Type": st.column_config.SelectboxColumn("Type", options=["Pulse", "Free"], default="Pulse"),
                               "on": st.column_config.CheckboxColumn("Microwave on", default=True),
                               "name": st.column_config.TextColumn("Stage name", default="Step"),
                               "duration": st.column_config.NumberColumn("Duration (µs)", min_value=.00001, default=.1),
                               "amplitude": st.column_config.NumberColumn("B₁ (mT)", min_value=0., max_value=2., default=amplitude),
                               "phase": st.column_config.NumberColumn("Phase (°)", min_value=-180., max_value=180., default=0.),
                               "frequency": st.column_config.NumberColumn(mode, default=frequency if mode.startswith("Frequency") else f0-frequency),
                               "shape": st.column_config.SelectboxColumn("Shape", options=list(SHAPES), default="Square")})
    st.caption("Change Order to reorder steps. Use the table’s add and delete controls to edit rows.")
    columns = st.columns(3)
    run = columns[0].button("Run sequence", type="primary")
    duplicate = columns[1].button("Duplicate selected order")
    reset = columns[2].button("Reset sequence")
    order = st.number_input("Order to duplicate", min_value=1, value=1, step=1)
    if reset:
        st.session_state.custom_source = [asdict(Stage("Free evolution", .2, frequency=frequency, on=False))]
        st.session_state.custom_revision += 1
        st.session_state.pop("custom_active", None)
        st.rerun()

    if run or duplicate:
        try:
            if not 1 <= len(table) <= 100:
                raise ValueError("Provide 1–100 steps.")
            sorted_rows = table.sort_values("Order", kind="stable").to_dict("records")
            stages = []
            copied = False
            for row in sorted_rows:
                number = int(row.pop("Order"))
                step_type = row.pop("Type", None)
                row["on"] = bool(row["on"]) and step_type != "Free"
                if not mode.startswith("Frequency"):
                    row["frequency"] = f0-row["frequency"]
                stage = Stage(**row)
                stages.append(stage)
                if duplicate and number == order and not copied:
                    stages.append(Stage(**{**asdict(stage), "name": stage.name + " (copy)"}))
                    copied = True
            if duplicate and not copied:
                raise ValueError("The selected order is missing from the table.")
            st.session_state.custom_source = [asdict(s) for s in stages]
            if run:
                st.session_state.custom_active = tuple(stages)
            st.session_state.custom_revision += 1
            st.rerun()
        except (ValueError, TypeError) as error:
            st.error(str(error))
    return st.session_state.get("custom_active", tuple(Stage(**row) for row in source))

