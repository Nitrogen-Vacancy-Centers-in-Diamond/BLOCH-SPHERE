import numpy as np
import pytest
from numpy.testing import assert_allclose

from experiments import interferometer
from physics.model import (TAU, Stage, calibration, effective_axis, evolve,
                           frame_transform, ground_hamiltonian, observables,
                           prepare, rabi, rabi_probability, stage_snapshot)

F0, OMEGA = 2814., rabi(.2)
ZERO = prepare(0, 0)
PLUS_Y = prepare(np.pi/2, np.pi/2)


def test_constants():
    assert_allclose(ground_hamiltonian(2), np.diag([2926, 0, 2814]))
    assert OMEGA == pytest.approx(3.9598, abs=1e-5)
    assert calibration(np.pi/2, .2) == pytest.approx(.06313, abs=5e-6)
    assert calibration(np.pi, .2) == pytest.approx(.12627, abs=5e-6)
    assert np.hypot(OMEGA, 2) == pytest.approx(4.436, abs=.001)
    assert (OMEGA/np.hypot(OMEGA, 2))**2 == pytest.approx(.797, abs=.001)
    assert np.isinf(calibration(np.pi, 0))
    assert_allclose(rabi_probability(np.arange(4.), 0, 0), 0)


def test_pure_state_invariants():
    trace = evolve((Stage("Drive", 1., .2, 30),), PLUS_Y, F0, 2812)
    populations, xyz, _, _ = observables(trace.states)
    assert_allclose(np.linalg.norm(trace.states, axis=1), 1, atol=1e-9)
    assert_allclose(populations.sum(axis=1), 1, atol=1e-9)
    assert_allclose(np.linalg.norm(xyz, axis=1), 1, atol=1e-9)


@pytest.mark.parametrize("delta", [0, 2])
def test_free_evolution(delta):
    reference = F0-delta
    trace = evolve((Stage("Idle", .8, frequency=reference, on=False),), PLUS_Y, F0, reference)
    populations, _, _, phase = observables(trace.states)
    assert_allclose(populations, np.full_like(populations, .5), atol=1e-9)
    assert_allclose(phase, np.pi/2-TAU*delta*trace.times, atol=2e-8)


@pytest.mark.parametrize("delta", [0, 2, -3])
def test_rabi(delta):
    reference = F0-delta
    trace = evolve((Stage("Drive", .8, .2, 40, reference),), ZERO, F0, reference)
    assert_allclose(abs(trace.states[:,1])**2, rabi_probability(trace.times, OMEGA, delta), atol=2e-8)


def pulse(angle, phase=0, shape="Square"):
    return Stage("Pulse", calibration(angle, .2, shape), .2, phase, F0, shape)


@pytest.mark.parametrize("angle,expected", [(np.pi/2, .5), (np.pi, 1), (2*np.pi, 0)])
@pytest.mark.parametrize("shape", ["Square", "Sine-squared", "Gaussian"])
def test_calibrated_pulses(angle, expected, shape):
    trace = evolve((pulse(angle, shape=shape),), ZERO, F0, F0)
    assert abs(trace.states[-1,1])**2 == pytest.approx(expected, abs=5e-8)


@pytest.mark.parametrize("phase,expected", [(0, [0,-1,0]), (90, [1,0,0]), (-90, [-1,0,0])])
def test_axis_and_rotation(phase, expected):
    stage = pulse(np.pi/2, phase)
    trace = evolve((stage,), ZERO, F0, F0)
    assert_allclose(observables(trace.states)[1][-1], expected, atol=1e-8)
    _, axis = stage_snapshot(trace, (stage,), 0, F0, F0, "Rotating · RWA")
    assert_allclose(axis, effective_axis(F0, F0, OMEGA, np.deg2rad(phase)), atol=1e-10)


def test_ramsey_and_echo_with_ideal_resonant_pulses():
    # Use resonant drive, and impose a static frequency shift during each idle.
    # The free propagator represents the ideal-pulse limit of a detuned sequence.
    beam = evolve((pulse(np.pi/2),), ZERO, F0, F0).states[-1]
    middle, last = pulse(np.pi), pulse(np.pi/2)
    for tau in [.05, .125, .25]:
        idle = Stage("Idle", tau, on=False)
        def wait(state):
            return evolve((idle,), state, F0+2, F0).states[-1]
        after_idle = wait(beam)
        ramsey = evolve((last,), after_idle, F0, F0).states[-1]
        assert abs(ramsey[1])**2 == pytest.approx(np.cos(TAU*tau)**2, abs=1e-8)
        refocused = evolve((middle,), after_idle, F0, F0).states[-1]
        echo = evolve((last,), wait(refocused), F0, F0).states[-1]
        assert abs(echo[1])**2 == pytest.approx(0, abs=1e-8)


def test_sequence_boundary_continuity_and_order():
    first, last = pulse(np.pi/2), pulse(np.pi/2, 90)
    stages = interferometer(first, None, last, .06, 0, F0)
    combined = evolve(stages, ZERO, F0, F0)
    assert np.all(np.diff(combined.times) > 0)
    first_end = evolve((first,), ZERO, F0, F0).states[-1]
    boundary = np.flatnonzero(combined.stage_ids == 1)[0]
    assert_allclose(combined.states[boundary], first_end, atol=1e-8)
    assert combined.times[boundary] == first.duration


def test_exact_frame_conversion_and_phase_convention():
    stages = (Stage("Driven", .008, .2, 90, F0),)
    lab = evolve(stages, ZERO, F0, F0, frame="Laboratory · exact")
    rotating = evolve(stages, ZERO, F0, F0, frame="Rotating · exact")
    assert_allclose(frame_transform(lab.states, lab.times, F0), rotating.states, atol=1e-12)
    assert_allclose(frame_transform(rotating.states, rotating.times, F0, inverse=True), lab.states, atol=1e-12)
    assert np.max(np.diff(lab.times)) <= 1/(24*F0)
    assert observables(rotating.states)[1][-1, 0] < 0


def test_undefined_relative_phase_and_separate_unwrap_intervals():
    states = np.array([prepare(np.pi/2, p) if p is not None else ZERO
                       for p in (3, -3, None, -3, 3)])
    _, _, wrapped, unwrapped = observables(states)
    assert np.isnan(wrapped[2]) and np.isnan(unwrapped[2])
    assert_allclose(unwrapped[[0,1,3,4]], [3, TAU-3, -3, 3-TAU])

