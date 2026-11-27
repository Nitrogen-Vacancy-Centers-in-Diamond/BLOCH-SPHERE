"""Single-page controls and synchronized readouts for the NV-center qubit."""
import time

import numpy as np
import streamlit as st

import bloch_component
from physics.model import (D, GAMMA, TAU, Stage, calibration, evolve, observables,
                           prepare, rabi, rabi_probability, stage_snapshot)
import visualization as viz

TITLE = "Interactive NV-Center Quantum Laboratory"
INITIAL, FREE, RABI, PULSE = "Initial State", "Free Evolution", "Rabi", "Pulse Control"
MODES = (INITIAL, FREE, RABI, PULSE)
PRESETS = {"|0⟩": (0, 0), "|1⟩": (180, 0), "+X": (90, 0), "−X": (90, 180),
           "+Y": (90, 90), "−Y": (90, -90)}

st.set_page_config(page_title=TITLE, layout="wide")
st.markdown("""<style>
.block-container { max-width: 1200px; padding: 2.75rem 1.6rem 3rem; }
h1 { font-size: clamp(1.65rem, 4vw, 2.2rem) !important; padding-top: 0 !important; }
h2 { font-size: 1.16rem !important; padding-top: .25rem !important; }
[data-testid="stHorizontalBlock"] { gap: 1rem; }
[data-testid="stSlider"] [data-testid="stWidgetLabel"] { min-height: 0; margin-bottom: 0; }
[data-testid="stSlider"] [data-testid="stWidgetLabel"] p { font-size: .96rem; }
.st-key-mode button { border-radius: 1.3rem; padding-inline: .85rem; }
.st-key-controls [data-testid="stVerticalBlock"] { gap: .48rem; }
@media (max-width: 650px) {
  .block-container { padding-inline: .9rem; }
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
  [data-testid="stColumn"] { min-width: min(100%, 225px); }
  .st-key-transport [data-testid="stColumn"] { min-width: 0; flex: 1 1 29%; }
}
</style>""", unsafe_allow_html=True)


@st.cache_data(max_entries=20, show_spinner=False)
def simulate(stages, initial, transition, carrier):
    trace = evolve(stages, initial, transition, carrier, samples=501)
    return trace, observables(trace.states)


def program(mode, duration, pulse_duration, amplitude, phase, carrier, enabled):
    """Build one drive or a square pulse and its remaining free interval."""
    if mode == INITIAL:
        return ()
    if mode == FREE or not enabled or amplitude == 0:
        return (Stage("Free evolution", duration, frequency=carrier, on=False),)
    drive_time = min(pulse_duration, duration) if mode == PULSE else duration
    drive = Stage("Microwave ON", drive_time, amplitude, phase, carrier)
    if drive_time < duration:
        return (drive, Stage("Free evolution", duration-drive_time, frequency=carrier, on=False))
    return (drive,)


def set_state(theta, phase):
    st.session_state.update(theta=theta, initial_phase=phase)


def transition():
    return D-GAMMA*st.session_state.field


def sync_frequency():
    st.session_state.frequency = round(transition()-st.session_state.detuning, 6)


def sync_detuning():
    st.session_state.detuning = round(transition()-st.session_state.frequency, 6)


def resonance():
    st.session_state.detuning = 0.
    sync_frequency()


def calibrate(angle):
    st.session_state.pulse_duration = float(calibration(angle, st.session_state.amplitude))


def controls(mode):
    state = st.session_state
    for key, value in dict(theta=90, initial_phase=90, field=2., amplitude=.2,
                           detuning=2., frequency=2812., pulse_duration=.06313).items():
        state.setdefault(key, value)
    initial_only = mode == INITIAL
    drive_controls = mode in (RABI, PULSE)
    st.subheader("Interactive controls")
    theta = st.slider("Initial θ (°)", 0, 180, key="theta")
    phase = st.slider("Initial φ (°)", -180, 180, key="initial_phase")
    st.caption("State presets")
    for col, (name, angles) in zip(st.columns(6), PRESETS.items()):
        col.button(name, key=f"prepare-{name}", width="stretch", on_click=set_state, args=angles)
    st.slider("Static field B₀ (mT)", 0., 10., step=.01, key="field", on_change=sync_frequency)
    amplitude = st.slider("Microwave B₁ (mT)", 0., 2., step=.001, key="amplitude", disabled=not drive_controls)
    f0 = transition()
    frequency_col, resonance_col = st.columns([2, 1], vertical_alignment="bottom")
    carrier = frequency_col.number_input("Microwave frequency (MHz)", min_value=f0-2500,
                                        max_value=f0+2500, step=.01, key="frequency",
                                        disabled=initial_only, on_change=sync_detuning)
    resonance_col.button("Set to Resonance", disabled=initial_only, on_click=resonance, width="stretch")
    st.slider("Detuning Δ (MHz)", -2500., 2500., step=.01, key="detuning",
              disabled=initial_only, on_change=sync_frequency)
    microwave_phase = st.slider("Microwave phase (°)", -180, 180, value=0,
                                key="microwave_phase", disabled=not drive_controls)
    pulse_duration = st.number_input("Pulse duration (µs)", min_value=.00001, step=.001,
                                     format="%.5f", key="pulse_duration", disabled=mode != PULSE)
    if mode == PULSE:
        st.caption("Resonant square-pulse calibrations")
        for col, (label, angle) in zip(st.columns(3), (("π/2 pulse", np.pi/2),
                                     ("π pulse", np.pi), ("2π pulse", TAU))):
            col.button(label, disabled=amplitude == 0, width="stretch", on_click=calibrate, args=(angle,))
        if state.detuning:
            st.caption("Detuning tilts the axis, so these durations may give different rotations.")
    enabled = st.toggle("Microwave", value=True, key="microwave", disabled=not drive_controls) if drive_controls else False
    if not drive_controls:
        st.toggle("Microwave", value=False, key="microwave_inactive", disabled=True)
        if "microwave" in state:
            state.microwave = state.microwave
    duration = st.number_input("Total simulation duration (µs)", .01, 5., .5, step=.01,
                               disabled=initial_only)
    if mode == PULSE and pulse_duration >= duration and enabled and amplitude:
        st.caption("The pulse reaches the end of this simulation. Increase total duration to see free evolution.")
    if drive_controls and enabled and amplitude:
        gap = abs(D+GAMMA*state.field-carrier)
        bandwidth = 1/min(pulse_duration, duration) if mode == PULSE else 1/duration
        if gap <= 5*max(rabi(amplitude), bandwidth):
            st.warning("The microwave may also address |mₛ = +1⟩. The two-level model may be unreliable here.")
        if abs(f0-carrier) > .1*carrier:
            st.warning("This carrier is far from the transition. The rotating-wave approximation may be unreliable.")
    initial = prepare(np.deg2rad(theta), np.deg2rad(phase))
    stages = program(mode, duration, pulse_duration, amplitude, microwave_phase, carrier, enabled)
    return initial, stages, f0, carrier, amplitude


def seek(times):
    state = st.session_state
    if state.playing:
        return
    target = state.time_cursor
    index = int(np.argmin(abs(times-target)))
    if index != state.cursor:
        state.update(cursor=index, playing=False)


def playback(times, signature):
    state = st.session_state
    if state.get("signature") != signature:
        state.update(signature=signature, cursor=0, playing=False)
    static = len(times) == 1
    duration = float(times[-1])
    with st.container(key="transport"):
        cols = st.columns([1, 1, 1, 1, 1, 1.05])
        reset = cols[0].button("Restart", disabled=static, width="stretch")
        back = cols[1].button("Back", disabled=static, width="stretch")
        play = cols[2].button("Play", disabled=static, width="stretch")
        pause = cols[3].button("Pause", disabled=static, width="stretch")
        step = cols[4].button("Step", disabled=static, width="stretch")
        speed = cols[5].selectbox("Playback speed", [.25, .5, 1., 2., 4.], index=2,
                                  format_func=lambda value: f"{value:g}×",
                                  disabled=static, label_visibility="collapsed")
    if reset or back or step:
        state.cursor = 0 if reset else int(np.clip(state.cursor + (1 if step else -1), 0, len(times)-1))
        state.playing = False
        st.rerun()
    if play:
        if state.cursor == len(times)-1:
            state.cursor = 0
        state.update(playing=True, clock=time.monotonic(), elapsed=float(times[state.cursor]))
        st.rerun()
    if pause:
        state.playing = False
        st.rerun()
    if state.playing:
        now = time.monotonic()
        state.elapsed += (now-state.clock)*duration*speed/7
        state.clock = now
        state.cursor = min(len(times)-1, int(np.searchsorted(times, state.elapsed, side="right"))-1)
        if state.cursor == len(times)-1:
            state.playing = False
            st.rerun()
    return state.cursor


def chart(fig, key):
    st.plotly_chart(fig, key=key, width="stretch", config=viz.PLOT_CONFIG)


def explanation(mode, stages, stage, detuning):
    if mode == INITIAL:
        return "θ sets the populations. The initial φ sets the azimuth. At the poles, one amplitude vanishes and its relative phase is undefined."
    if stage.driven and abs(detuning) < 1e-9:
        return "On resonance, the microwave phase sets the rotation axis in the XY plane. The amplitude sets the angular speed."
    if stage.driven:
        return "Detuning tilts the axis out of the XY plane. From |0⟩, the maximum transfer is Ω²/(Ω² + Δ²)."
    prefix = "The pulse has ended. " if len(stages) > 1 else ""
    if abs(detuning) < 1e-9:
        return prefix + "The coupling and detuning are both zero, so the state is stationary in the rotating frame."
    return prefix + "The Hamiltonian is diagonal. Populations remain constant, and the relative phase changes at −2πΔ radians per microsecond."


def readouts(mode, trace, data, index, stages, stage, matrix, axis, f0, carrier, amplitude):
    populations, xyz, wrapped, unwrapped = data
    time_us = trace.times[index]
    pop = populations[index]
    c0, c1 = trace.states[index]
    phase = wrapped[index]
    left, right = st.columns(2)
    with left:
        st.subheader("Population evolution")
        st.write(f"**P₀** {pop[0]:.5f} · **P₁** {pop[1]:.5f} · **Sum** {sum(pop):.5f}")
        if stages:
            curves = [("P₀", populations[:,0], viz.BLUE), ("P₁", populations[:,1], viz.RED)]
            if mode == RABI and stage.driven and populations[0,1] < 1e-9:
                analytical = rabi_probability(trace.times, rabi(amplitude), f0-carrier)
                curves.append(("P₁ analytical", analytical, viz.GRAY))
                st.caption(f"Maximum |0⟩ transfer · {(rabi(amplitude)/np.linalg.norm(axis))**2:.2%}")
            chart(viz.signals(trace, stages, curves, index, "Population", y_range=[0, 1]), "populations")
    with right:
        st.subheader("Relative phase evolution")
        st.write(f"**φ** {phase:+.4f} rad · {np.rad2deg(phase):+.2f}°" if np.isfinite(phase)
                 else "**φ** undefined near a pole")
        if stages:
            phase_mode = st.radio("Phase", ["Wrapped", "Unwrapped"], horizontal=True)
            values = wrapped.copy() if phase_mode == "Wrapped" else unwrapped
            if phase_mode == "Wrapped":
                values[np.r_[False, abs(np.diff(values)) > np.pi]] = np.nan
            chart(viz.signals(trace, stages, [("φ", values, viz.PURPLE)], index, "Phase (rad)"), "phase")
    if stages:
        st.subheader("Microwave pulse timeline")
        chart(viz.timeline(trace, stages, index), "timeline")
    st.subheader("Current quantum state")
    st.write(f"**c₀** {c0.real:+.5f}{c0.imag:+.5f}i · **c₁** {c1.real:+.5f}{c1.imag:+.5f}i")
    st.write("**Bloch (x, y, z)** " + ", ".join(f"{v:+.5f}" for v in xyz[index]))
    if stage is not None:
        st.subheader("Current Hamiltonian")
        def entry(value):
            if abs(value.imag) < 1e-9:
                return f"{value.real:.6g}"
            return f"{value.real:.6g}{value.imag:+.6g}i"
        st.latex(rf"\frac{{H_{{\mathrm{{{'rot' if stage.driven else 'free'}}}}}}}{{h}}="
                 r"\begin{pmatrix}" + r"\\".join(" & ".join(map(entry, row)) for row in matrix)
                 + r"\end{pmatrix}\ \mathrm{MHz}")
        for col, label, value in zip(st.columns(3), ("Transition f₀ (MHz)", "Rabi Ω (MHz)", "Detuning Δ (MHz)"),
                                      (f0, rabi(amplitude), f0-carrier)):
            col.metric(label, f"{value:.4f}")
        st.write(f"**Active Ω** {rabi(stage.amplitude) if stage.driven else 0:.4f} MHz · "
                 f"**Effective Ω** {np.linalg.norm(axis):.4f} MHz")
        st.write("**Effective axis (MHz)** " + ", ".join(f"{v:+.4f}" for v in axis))
    with st.expander("What is happening to the qubit?", expanded=True):
        st.write(explanation(mode, stages, stage, f0-carrier))
        st.caption("This sphere represents the |mₛ = 0⟩ and |mₛ = −1⟩ subspace of the NV center’s spin-1 ground state.")


def main():
    st.title(TITLE)
    st.caption("Closed electron-spin qubit in the rotating frame")
    mode = st.segmented_control("Experiment", MODES, default=RABI, key="mode",
                                selection_mode="single", label_visibility="collapsed") or RABI

    @st.fragment
    def dashboard():
        left, right = st.columns([1, 1.12], gap="medium")
        with left, st.container(key="controls"):
            initial, stages, f0, carrier, amplitude = controls(mode)
        trace, data = simulate(stages, initial, f0, carrier)
        with right:
            st.subheader("3D Bloch sphere")
            sphere = st.container()
            index = playback(trace.times, (mode, stages, tuple(initial), f0, carrier))
            if stages:
                st.session_state.time_cursor = float(trace.times[index])
                st.slider("Simulation time (µs)", 0., float(trace.times[-1]),
                          step=min(float(trace.times[-1])/10000, float(np.min(np.diff(trace.times)))/2),
                          key="time_cursor",
                          format="%.5f", on_change=seek, args=(trace.times,),
                          disabled=st.session_state.playing)
            stage = stages[trace.stage_ids[index]] if stages else None
            matrix, axis = stage_snapshot(trace, stages, index, f0, carrier, "Rotating · RWA")
            status = "Microwave ON" if stage and stage.driven else "Microwave OFF"
            st.caption(f"{trace.times[index]:.5f} µs · {status}" if stages else "Prepared state")
            with st.popover("Sphere display"):
                options = {"trajectory": st.checkbox("Show trajectory", True),
                           "axis": st.checkbox("Show rotation axis", True)}
                if st.button("Reset camera"):
                    st.session_state.camera = st.session_state.get("camera", 0)+1
            camera = st.session_state.get("camera", 0)
            with sphere:
                bloch_component.draw(viz.sphere(data[1], trace, stages, index, axis, options, camera),
                                     "bloch-main", camera, viz.PLOT_CONFIG, st.session_state.playing)
        readouts(mode, trace, data, index, stages, stage, matrix, axis, f0, carrier, amplitude)

    dashboard()


if __name__ == "__main__":
    main()

