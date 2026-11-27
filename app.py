"""NV Quantum Lab · run with streamlit run app.py."""
import time
from dataclasses import asdict
import json

import numpy as np
import pandas as pd
import streamlit as st

import bloch_component
import controls
import experiments as exp
from physics.model import (AREAS, D, GAMMA, SHAPES, TAU, Stage, calibration, evolve,
                           ground_hamiltonian, levels, observables, rabi,
                           rabi_probability, stage_snapshot)
import visualization as viz

st.set_page_config(page_title="NV Quantum Lab", page_icon="💎", layout="wide")
RWA, LAB, EXACT_ROT = "Rotating · RWA", "Laboratory · exact", "Rotating · exact"


@st.cache_data(show_spinner="Solving Schrödinger evolution…", max_entries=24)
def simulate(stages, initial, f0, reference, samples, frame, threshold):
    trace = evolve(stages, initial, f0, reference, samples, frame)
    return trace, observables(trace.states, threshold)


@st.cache_data(show_spinner="Sweeping free-evolution time…", max_entries=12)
def fringe(initial, first, last, f0, carrier, maximum):
    taus = np.linspace(0, maximum, 101)
    probabilities = []
    for tau in taus:
        stages = exp.interferometer(first, None, last, tau, 0, carrier)
        trace = evolve(stages, initial, f0, carrier, 2)
        probabilities.append(abs(trace.states[-1, 1])**2)
    return taus, np.array(probabilities)


def chart(figure, key):
    st.plotly_chart(figure, key=key, width="stretch", config=viz.PLOT_CONFIG)


def build_program(experiment, f0, carrier, amplitude, phase, enabled):
    if experiment in (exp.FREE, exp.RESONANT, exp.DETUNED, exp.COMPARE):
        with st.sidebar:
            duration = st.slider("Total duration (µs)", .01, 5., 1., step=.01)
        active = (experiment != exp.FREE and enabled) or experiment == exp.COMPARE
        return (Stage("Microwave drive" if active else "Free evolution",
                      duration, amplitude, phase, carrier, on=active),)
    if experiment == exp.PULSE:
        with st.sidebar:
            shape = st.selectbox("Pulse shape", SHAPES)
            preset = st.selectbox("Rotation angle", ["π/2", "π", "2π", "Arbitrary"])
            degrees = st.number_input("Angle (°)", 1., 720., 45.) if preset == "Arbitrary" else {
                "π/2": 90, "π": 180, "2π": 360}[preset]
            direction = st.selectbox("Pulse axis", ["Custom phase", "X", "Y", "−X", "−Y"])
            if direction != "Custom phase":
                phase = {"X": 0, "Y": 90, "−X": 180, "−Y": -90}[direction]
            duration = controls.pulse_duration("Pulse", np.deg2rad(degrees), amplitude, shape, "single")
            idle = st.slider("Free evolution after pulse (µs)", 0., 5., .2, step=.01)
        st.caption(f"Resonant pulse area · {360*rabi(amplitude)*duration*AREAS[shape]:.2f}° at the selected duration and amplitude.")
        stages = (Stage("Microwave pulse", duration, amplitude, phase, carrier, shape, enabled),)
        return (*stages, Stage("Free evolution", idle, frequency=carrier, on=False)) if idle else stages
    if experiment in (exp.RAMSEY, exp.ECHO):
        with st.sidebar:
            def pulse(title, angle, identity):
                with st.expander(title):
                    field = st.number_input(f"{title} B₁ (mT)", 0., 2., amplitude, step=.01,
                                            key=f"field-{experiment}-{identity}")
                    azimuth = st.slider(f"{title} phase (°)", -180, 180, int(phase), key=f"phase-{experiment}-{identity}")
                    duration = controls.pulse_duration(title, angle, field, "Square", f"{experiment}-{identity}")
                return Stage(title, duration, field, azimuth, carrier, on=enabled)

            first = pulse("Preparation π/2", np.pi/2, "first")
            middle = pulse("Refocusing π", np.pi, "middle") if experiment == exp.ECHO else None
            last = pulse("Readout π/2", np.pi/2, "last")
            idle = st.slider("Free interval τ (µs)", 0., 5., .2, step=.01)
            second = st.slider("Second free interval (µs)", 0., 5., .2, step=.01) if middle else 0.
        return exp.interferometer(first, middle, last, idle, second, carrier)
    if experiment == exp.CUSTOM:
        return controls.custom_program(amplitude, carrier)
    return ()


def playback(signature, times):
    session = st.session_state
    if session.get("play_signature") != signature:
        session.update(play_signature=signature, cursor=0, playing=False, carry=0.)
    if len(times) == 1:
        return 0
    duration = float(times[-1])
    columns = st.columns(6)
    if columns[0].button("Play", width="stretch"):
        if session.cursor == len(times)-1:
            session.cursor = 0
        session.update(playing=True, last_tick=time.monotonic(), carry=float(times[session.cursor]))
        st.rerun()
    if columns[1].button("Pause", width="stretch"):
        session.playing = False
        st.rerun()
    if columns[2].button("Restart", width="stretch"):
        session.update(cursor=0, playing=False, carry=0.)
        st.rerun()
    for col, label, change in ((columns[3], "Back", -1), (columns[4], "Step", 1)):
        if col.button(label, width="stretch"):
            session.update(cursor=int(np.clip(session.cursor+change, 0, len(times)-1)), playing=False)
            st.rerun()
    speed = columns[5].selectbox("Playback speed", [.25, .5, 1., 2., 4.], index=2,
                                 format_func=lambda n: f"{n:g}×", label_visibility="collapsed")
    if session.playing:
        now = time.monotonic()
        session.carry += (now - session.last_tick) * duration * speed / 8
        session.last_tick = now
        session.cursor = min(len(times)-1, int(np.searchsorted(times, session.carry, side="right"))-1)
        if session.carry >= duration:
            session.playing = False
            st.rerun()
    session.time_cursor = float(times[session.cursor])
    st.slider("Simulation time (µs)", 0.0, duration, key="time_cursor",
              step=min(duration/1000, float(np.min(np.diff(times)))), format="%.6f",
              help="Scrub to the closest stored sample.",
              on_change=seek, args=(times,))
    return session.cursor


def seek(times):
    session = st.session_state
    value = session.time_cursor
    right = int(np.clip(np.searchsorted(times, value), 1, len(times)-1))
    session.cursor = right if abs(times[right]-value) < abs(times[right-1]-value) else right-1
    session.playing = False


def snapshot(trace, values, index, stages, f0, reference, frame):
    pops, xyz, relative, _ = values
    matrix, axis = stage_snapshot(trace, stages, index, f0, reference, frame)
    stage = stages[trace.stage_ids[index]].name if stages else "State preparation"
    st.markdown(f"**{stage}** · {trace.times[index]:.7g} µs")
    st.write(f"P₀ **{pops[index,0]:.5f}** · P₁ **{pops[index,1]:.5f}**")
    phase = relative[index]
    st.write(f"Relative phase **{np.rad2deg(phase):.3f}°**" if np.isfinite(phase) else
             "Relative phase is undefined at this population threshold.")
    st.write(f"Bloch coordinates **({xyz[index,0]:+.4f}, {xyz[index,1]:+.4f}, {xyz[index,2]:+.4f})**")
    st.code("  ".join(f"c{j} = {value.real:+.5f}{value.imag:+.5f}i"
                     for j, value in enumerate(trace.states[index])), language=None)
    if matrix is not None:
        st.caption("Current Hamiltonian H/h (MHz)")
        st.code("\n".join("  ".join(f"{v.real:+10.4f}{v.imag:+.4f}i" for v in row)
                          for row in matrix), language=None)
        rate = np.linalg.norm(axis)
        st.caption(f"{'Effective' if frame == RWA else 'Instantaneous'} angular-generator components / 2π (MHz)")
        st.write(f"**({axis[0]:+.4f}, {axis[1]:+.4f}, {axis[2]:+.4f})** · magnitude **{rate:.4f} MHz**")
    return axis


def draw_dashboard(experiment, signature, stages, f0, reference, frame, result, secondary):
    trace, values = result
    pops, xyz, wrapped, unwrapped = values

    @st.fragment(run_every=.25 if st.session_state.get("playing", False) else None)
    def dashboard():
        index = playback(signature, trace.times)
        with st.popover("Bloch display"):
            options = {"trajectory": st.radio("Trajectory", ["Complete", "Traveled", "Hidden"]),
                       "axis": st.checkbox("Rotation axis", True),
                       "endpoints": st.checkbox("Initial and final states", True)}
            if st.button("Reset camera"):
                st.session_state.camera = st.session_state.get("camera", 0)+1
        camera = st.session_state.get("camera", 0)
        if secondary is None:
            left, right = st.columns([2.1, 1])
            with right:
                st.subheader("State readout")
                axis = snapshot(trace, values, index, stages, f0, reference, frame)
            with left:
                bloch_component.draw(viz.sphere(xyz, trace, stages, index, axis, options, camera),
                                     "bloch-main", camera, viz.PLOT_CONFIG)
        else:
            other_trace, other_values, other_stages = secondary
            other_index = int(np.argmin(abs(other_trace.times-trace.times[index])))
            for col, label, t, v, j, sequence in zip(st.columns(2), ("Microwave ON", "Microwave OFF"),
                    (trace, other_trace), (values, other_values), (index, other_index), (stages, other_stages)):
                with col:
                    st.subheader(label)
                    _, axis = stage_snapshot(t, sequence, j, f0, reference, frame)
                    bloch_component.draw(viz.sphere(v[1], t, sequence, j, axis, options, camera),
                                         f"bloch-{label}", camera, viz.PLOT_CONFIG)
                    snapshot(t, v, j, sequence, f0, reference, frame)
        if not stages:
            return
        phase_mode = st.radio("Relative phase display", ["Wrapped", "Unwrapped"], horizontal=True)
        phase_values = wrapped if phase_mode == "Wrapped" else unwrapped
        population_curves = [("P₀", pops[:,0], viz.BLUE, "solid"), ("P₁", pops[:,1], viz.RED, "solid")]
        phase_curves = [("Relative phase", np.rad2deg(phase_values), viz.PURPLE, "solid")]
        if secondary is not None:
            other_trace, other_values, _ = secondary
            for j, color in enumerate((viz.BLUE, viz.RED)):
                population_curves.append((f"P{j} · OFF", np.interp(trace.times, other_trace.times, other_values[0][:,j]), color, "dash"))
            phase_curves.append(("Relative phase · OFF", np.rad2deg(other_values[2 if phase_mode == "Wrapped" else 3]),
                                 viz.GRAY, "dash"))
        if experiment in (exp.RESONANT, exp.DETUNED) and frame == RWA and abs(pops[0,1]) < 1e-12 and reference == stages[0].frequency:
            analytical = rabi_probability(trace.times, rabi(stages[0].amplitude) if stages[0].driven else 0., f0-reference)
            population_curves.append(("P₁ analytical", analytical, viz.GRAY, "dash"))
            st.caption(f"Largest numerical–analytical population difference · {max(abs(analytical-pops[:,1])):.2e}")
        if experiment == exp.FREE and np.isfinite(wrapped[0]):
            analytical = wrapped[0] - TAU*(f0 if frame == LAB else f0-reference)*trace.times
            if phase_mode == "Wrapped":
                analytical = np.angle(np.exp(1j*analytical))
            phase_curves.append(("Analytical phase", np.rad2deg(analytical), viz.GRAY, "dash"))
            error = abs(np.angle(np.exp(1j*(wrapped-analytical))))
            st.caption(f"Largest numerical–analytical phase difference · {np.nanmax(error):.2e} rad")
        first, second = st.columns(2)
        with first:
            st.subheader("Populations")
            chart(viz.signals(trace.times, population_curves, index, "Probability", trace.starts), "populations")
        with second:
            st.subheader("Relative phase")
            chart(viz.signals(trace.times, phase_curves, index, "Phase (°)", trace.starts), "relative")
        st.subheader("Bloch coordinates")
        chart(viz.signals(trace.times, [(label, xyz[:,j], color, "solid")
                         for j, (label,color) in enumerate(zip("XYZ", (viz.BLUE,viz.RED,viz.GREEN)))],
                         index, "Expectation value", trace.starts), "coordinates")
        st.caption("Phase traces have gaps when one population is below the threshold. Near a pole, a large azimuth change can correspond to little motion on the sphere.")
        left, right = st.columns(2)
        amplitude_plot, phase_plot = viz.timeline(trace, stages, index)
        with left:
            st.subheader("Microwave envelope")
            chart(amplitude_plot, "envelope")
        with right:
            st.subheader("Microwave phase")
            chart(phase_plot, "pulse-phase")

    dashboard()


@st.cache_data(max_entries=8)
def export_csv(trace, values):
    pops, xyz, wrapped, unwrapped = values
    states = trace.states
    return pd.DataFrame(dict(time_us=trace.times, stage=trace.stage_ids+1, P0=pops[:,0], P1=pops[:,1],
                             x=xyz[:,0], y=xyz[:,1], z=xyz[:,2], phase_rad=wrapped,
                             unwrapped_phase_rad=unwrapped, c0_real=states[:,0].real,
                             c0_imag=states[:,0].imag, c1_real=states[:,1].real,
                             c1_imag=states[:,1].imag)).to_csv(index=False)


def main():
    st.title("NV Quantum Lab")
    experiment = st.sidebar.selectbox("Experiment", list(exp.LESSONS), index=4, key="experiment")
    st.markdown(f"### {experiment}")
    with st.sidebar:
        field = st.slider("Axial magnetic field B₀ (mT)", 0., 10., 2., step=.01)
        f0 = float(levels(field)[2])
        st.session_state.field_transition = f0
        st.caption(f"|0⟩ ↔ |−1⟩ · {f0:.2f} MHz")
        if experiment == exp.ENERGY:
            initial = None
        else:
            initial = controls.state_control(experiment)
        driven_experiment = experiment not in (exp.ENERGY, exp.STATE, exp.FREE)
        carrier, amplitude, phase, enabled = f0, 0., 0., False
        if driven_experiment:
            with st.expander("Microwave settings", expanded=True):
                enabled = True if experiment in (exp.COMPARE, exp.CUSTOM) else st.toggle("Microwave on", True)
                amplitude = st.slider("Microwave B₁ (mT)", 0., 2., .2, step=.001)
                phase = st.slider("Microwave phase (°)", -180, 180, 0)
                carrier = f0 if experiment == exp.RESONANT else controls.carrier_control(f0)
        frame, reference, samples, threshold = RWA, carrier, 500, 1e-8
        if experiment not in (exp.ENERGY, exp.STATE):
            with st.expander("Frame and sampling"):
                frame = st.radio("Reference frame", [RWA, LAB, EXACT_ROT])
                if frame != LAB and (experiment == exp.FREE or st.checkbox("Set independent reference")):
                    reference = st.number_input("Rotating reference (MHz)", 1., 6000., f0 if experiment == exp.FREE else carrier, step=.1)
                samples = st.slider("Requested simulation samples", 101, 2001, 501, step=100)
                exponent = st.slider("Phase population threshold (log₁₀)", -14, -2, -8)
                threshold = 10.**exponent
    with st.expander("What is happening to the qubit?"):
        description, suggestion = exp.LESSONS[experiment]
        st.write(description)
        st.markdown("**Try this experiment**")
        st.write(suggestion)

    if experiment == exp.ENERGY:
        columns = st.columns(3)
        for column, label, value in zip(columns, ("mₛ = +1", "mₛ = 0", "mₛ = −1"), levels(field)):
            column.metric(label, f"{value:.2f} MHz")
        st.latex(r"H_{\mathrm{ground}}/h = D S_z^2 + \gamma B_0 S_z")
        st.code(np.array2string(ground_hamiltonian(field)), language=None)
        first, second = st.columns([1, 2])
        diagram, sweep = viz.energy_figures(field)
        with first:
            chart(diagram, "level-diagram")
        with second:
            chart(sweep, "level-sweep")
        return

    stages = build_program(experiment, f0, carrier, amplitude, phase, enabled)
    if stages:
        detuning = f0-carrier
        omega = rabi(amplitude) if enabled else 0.
        general = np.hypot(omega, detuning)
        if experiment == exp.FREE:
            for column, label, value in zip(st.columns(3), ("Transition f₀", "Reference", "Detuning Δ"),
                                            (f0, reference, f0-reference)):
                column.metric(f"{label} (MHz)", f"{value:.3f}")
        else:
            for column, label, value in zip(st.columns(4), ("Transition f₀", "Carrier", "Detuning Δ", "Reference"),
                                            (f0, carrier, detuning, reference)):
                column.metric(f"{label} (MHz)", f"{value:.3f}")
        if driven_experiment:
            st.caption(f"Nominal Ω = {omega:.5g} MHz · Ωeff = {general:.5g} MHz"
                       + (f" · Rabi period {1/general:.5g} µs" if general else "")
                       + (f" · Maximum P₁ for |0⟩ = {(omega/general)**2:.4f}" if general and experiment in (exp.RESONANT, exp.DETUNED) else ""))
            if omega:
                st.caption(f"Resonant square calibration · π/2 {calibration(np.pi/2, amplitude):.6g} µs · π {calibration(np.pi, amplitude):.6g} µs · 2π {1/omega:.6g} µs")
        bad = [s.name for s in stages if s.driven and
               abs(D+GAMMA*field-s.frequency) <= 5*max(rabi(s.amplitude), 1/s.duration)]
        if bad:
            st.warning("The unused |+1⟩ transition may also be driven in " + ", ".join(bad) +
                       ". This estimate compares its detuning with drive strength and pulse bandwidth.")
        with st.expander("Frame, approximations, and conventions"):
            st.write("A rotating frame rephases the |1⟩ amplitude at the reference frequency. RWA additionally drops terms oscillating near twice the microwave carrier. The exact laboratory and exact rotating views retain these terms.")
            st.write("The supplied laboratory cosine uses +φ, while the supplied RWA phase gives a +Y axis at φ = 90°. Transforming the laboratory cosine to the rotating frame gives the opposite phase sign. Reverse φ in the exact models to compare with the supplied RWA phase convention.")
            st.write("All Hamiltonians shown are H/h in MHz. The solver receives 2πH/h in rad/µs.")
        if frame != RWA:
            st.info("Exact evolution samples at least 24 points per fastest carrier or transition cycle. Long sequences can be expensive.")
        elif any(s.driven and abs(f0-s.frequency) > .1*s.frequency for s in stages):
            st.warning("The selected carrier is far from the qubit transition. Counter-rotating terms may matter here.")
        if experiment in (exp.RAMSEY, exp.ECHO):
            if experiment == exp.RAMSEY:
                mode = st.radio("View", ["Sequence evolution", "Ramsey fringe"], horizontal=True)
                if mode == "Ramsey fringe":
                    limit = st.number_input("Fringe sweep range (µs)", .01, 10., 2.)
                    tau, p1 = fringe(initial, stages[0], stages[-1], f0, carrier, limit)
                    st.caption("Fringe sweep uses the carrier-referenced RWA with the configured finite pulses.")
                    chart(viz.signals(tau, [("Readout P₁", p1, viz.RED, "solid")], None, "Probability"), "ramsey-fringe")
            else:
                tau = sum(s.duration for s in stages if s.name.startswith("Free"))
                ramsey = exp.interferometer(stages[0], None, stages[-1], tau, 0, carrier)
                try:
                    comparison, _ = simulate(ramsey, initial, f0, reference, samples, frame, threshold)
                    st.metric("Ramsey final P₁ at equal total idle time", f"{abs(comparison.states[-1,1])**2:.5f}")
                except ValueError as error:
                    st.warning(str(error))

    try:
        result = simulate(stages, initial, f0, reference, samples, frame, threshold)
        secondary = None
        if experiment == exp.COMPARE:
            off = (Stage("Free evolution", stages[0].duration, amplitude, phase, carrier, on=False),)
            # Match exact driven sampling in the OFF trace even when the carrier is faster than f₀.
            other_trace, other_values = simulate(off, initial, f0, reference, len(result[0].times), frame, threshold)
            secondary = other_trace, other_values, off
    except (ValueError, RuntimeError) as error:
        st.error(str(error))
        return
    signature = (experiment, stages, tuple(initial), f0, reference, frame, samples)
    draw_dashboard(experiment, signature, stages, f0, reference, frame, result, secondary)
    with st.expander("Export experiment"):
        metadata = dict(experiment=experiment, B0_mT=field, f0_MHz=f0, carrier_MHz=carrier,
                        frame=frame, reference_MHz=reference, samples=samples, phase_threshold=threshold,
                        initial_state=[[float(v.real), float(v.imag)] for v in initial],
                        stages=[asdict(stage) for stage in stages])
        st.download_button("Download trajectory CSV", export_csv(*result), "nv-trajectory.csv", "text/csv")
        if secondary is not None:
            metadata["off_stages"] = [asdict(stage) for stage in secondary[2]]
            st.download_button("Download microwave-off CSV", export_csv(*secondary[:2]), "nv-microwave-off.csv", "text/csv")
        st.download_button("Download experiment JSON", json.dumps(metadata, indent=2), "nv-experiment.json", "application/json")


if __name__ == "__main__":
    main()

