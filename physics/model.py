"""Hamiltonians and time evolution in the basis |0>, |-1>."""
from dataclasses import dataclass
import math

import numpy as np
import qutip as qt

D = 2870.0
GAMMA = 28.0
TAU = 2 * np.pi
SHAPES = ("Square", "Gaussian", "Sine-squared")
GAUSSIAN_EDGE = math.exp(-4.5)
AREAS = {
    "Square": 1.0,
    "Sine-squared": 0.5,
    "Gaussian": (math.sqrt(2 * math.pi) * math.erf(3 / math.sqrt(2)) / 6
                 - GAUSSIAN_EDGE) / (1 - GAUSSIAN_EDGE),
}


@dataclass(frozen=True)
class Stage:
    name: str
    duration: float
    amplitude: float = 0.0
    phase: float = 0.0
    frequency: float = 2812.0
    shape: str = "Square"
    on: bool = True

    def __post_init__(self):
        if (not all(math.isfinite(v) for v in
                    (self.duration, self.amplitude, self.phase, self.frequency))
                or self.duration <= 0 or not 0 <= self.amplitude <= 2
                or not 0 < self.frequency <= 6000 or self.shape not in SHAPES):
            raise ValueError("Use finite parameters, positive duration, 0–2 mT amplitude, and 0–6000 MHz carrier.")

    @property
    def driven(self):
        return self.on and self.amplitude > 0


def levels(field):
    """E/h in full spin-1 order (+1, 0, -1)."""
    return np.array([D + GAMMA * field, 0, D - GAMMA * field])


def ground_hamiltonian(field):
    return np.diag(levels(field))


def rabi(amplitude):
    return GAMMA * amplitude / np.sqrt(2)


def prepare(theta, phase):
    return np.array([np.cos(theta / 2), np.exp(1j * phase) * np.sin(theta / 2)])


def envelope(shape, fraction):
    u = np.clip(fraction, 0, 1)
    if shape == "Gaussian":
        return (np.exp(-0.5 * (6 * (u - 0.5)) ** 2) - GAUSSIAN_EDGE) / (1 - GAUSSIAN_EDGE)
    if shape == "Sine-squared":
        return np.sin(np.pi * u) ** 2
    return np.ones_like(u)


def calibration(angle, amplitude, shape="Square"):
    """Resonant pulse duration for a given angle in radians."""
    omega = rabi(amplitude)
    return angle / (TAU * omega * AREAS[shape]) if omega > 0 else np.inf


def frame_transform(states, times, reference, inverse=False):
    """Map laboratory amplitudes to a fixed rotating reference, or vice versa."""
    out = np.array(states, dtype=complex, copy=True)
    out[..., 1] *= np.exp((-1 if inverse else 1) * 1j * TAU * reference * times)
    return out


def hamiltonian(f0, reference, omega, phase, carrier_phase=None):
    """Return H/h in MHz. A carrier phase selects the exact laboratory model."""
    if carrier_phase is not None:
        coupling = omega * np.cos(carrier_phase + phase)
        return np.array([[0, coupling], [coupling, f0]])
    coupling = 0.5 * omega * np.exp(-1j * phase)
    return np.array([[0, coupling], [coupling.conjugate(), f0 - reference]])


def effective_axis(f0, reference, omega, phase):
    return np.array([omega * np.cos(phase), omega * np.sin(phase), reference - f0])


def drive(stage, local_time, start, reference, accumulated):
    """Carrier offset integrated over preceding stages, in radians."""
    omega = rabi(stage.amplitude) * envelope(stage.shape, local_time / stage.duration) if stage.driven else np.zeros_like(local_time)
    offset = accumulated + TAU * (stage.frequency - reference) * local_time
    return omega, np.deg2rad(stage.phase) - offset, TAU * reference * (start + local_time) + offset


@dataclass
class Trajectory:
    times: np.ndarray
    states: np.ndarray
    stage_ids: np.ndarray
    starts: np.ndarray
    offsets: np.ndarray


def evolve(stages, initial, f0, reference, samples=500, frame="Rotating · RWA"):
    """Integrate each stage from the previous final ket on a shared time axis."""
    if not stages:
        return Trajectory(np.array([0.0]), np.array([initial]), np.array([0]), np.array([]), np.array([]))
    durations = np.array([stage.duration for stage in stages])
    ends = np.cumsum(durations)
    starts = np.r_[0, ends[:-1]]
    offsets = TAU * np.r_[0, np.cumsum([(s.frequency - reference) * s.duration for s in stages[:-1]])]
    exact = frame != "Rotating · RWA"
    times, states, ids = [], [], []
    ket = qt.Qobj(initial)
    for index, (stage, start, offset) in enumerate(zip(stages, starts, offsets)):
        count = max(2, math.ceil((samples - 1) * stage.duration / ends[-1]) + 1)
        carrier = max(f0, stage.frequency) if stage.driven else f0
        if exact:
            count = max(count, math.ceil(24 * carrier * stage.duration) + 1)
        else:
            rate = max(abs(f0 - reference) + rabi(stage.amplitude),
                       abs(stage.frequency - reference) if stage.driven else 0)
            count = max(count, math.ceil(16 * rate * stage.duration) + 1)
        if count > 500_000 or sum(map(len, times)) + count > 500_000:
            raise ValueError("This sequence needs over 500,000 samples. Shorten the duration or reduce the reference offset.")
        grid = np.linspace(0, stage.duration, count)
        options = {"atol": 1e-10, "rtol": 1e-10, "nsteps": 10000, "method": "vern9"}
        if exact and stage.driven:
            options["max_step"] = 1 / (24 * carrier)

        def at_time(t):
            omega, phase, carrier_phase = drive(stage, t, start, reference, offset)
            matrix = (hamiltonian(f0, 0, omega, np.deg2rad(stage.phase), carrier_phase)
                      if exact else hamiltonian(f0, reference, omega, phase))
            return qt.Qobj(TAU * matrix)

        constant = (not stage.driven or
                    (not exact and stage.shape == "Square" and stage.frequency == reference))
        result = qt.sesolve(at_time(0) if constant else qt.QobjEvo(at_time), ket, grid, options=options)
        ket = result.states[-1]
        keep = slice(None, -1) if index < len(stages) - 1 else slice(None)
        times.append(start + grid[keep])
        states.append(np.array([state.full().ravel() for state in result.states[keep]]))
        ids.append(np.full(len(times[-1]), index))
    t = np.concatenate(times)
    amplitudes = np.concatenate(states)
    if frame == "Rotating · exact":
        amplitudes = frame_transform(amplitudes, t, reference)
    return Trajectory(t, amplitudes, np.concatenate(ids), starts, offsets)


def observables(states, threshold=1e-8):
    populations = abs(states) ** 2
    coherence = states[:, 0].conj() * states[:, 1]
    xyz = np.column_stack((2 * coherence.real, 2 * coherence.imag, populations[:, 0] - populations[:, 1]))
    wrapped = np.where(np.min(populations, axis=1) > threshold, np.angle(coherence), np.nan)
    unwrapped = wrapped.copy()
    boundaries = np.flatnonzero(np.diff(np.r_[False, np.isfinite(wrapped), False]))
    for start, stop in boundaries.reshape(-1, 2):
        unwrapped[start:stop] = np.unwrap(wrapped[start:stop])
    return populations, xyz, wrapped, unwrapped


def rabi_probability(times, omega, detuning):
    rate = np.hypot(omega, detuning)
    return (omega / rate) ** 2 * np.sin(np.pi * rate * times) ** 2 if rate else np.zeros_like(times)


def stage_snapshot(trace, stages, index, f0, reference, frame):
    if not stages:
        return None, None
    stage_id = trace.stage_ids[index]
    stage = stages[stage_id]
    local_time = trace.times[index] - trace.starts[stage_id]
    omega, phase, carrier_phase = drive(stage, local_time, trace.starts[stage_id], reference, trace.offsets[stage_id])
    if frame == "Rotating · RWA":
        return hamiltonian(f0, reference, omega, phase), effective_axis(f0, reference, omega, phase)
    lab = hamiltonian(f0, 0, omega, np.deg2rad(stage.phase), carrier_phase)
    if frame == "Laboratory · exact":
        matrix = lab
    else:
        phasor = np.exp(1j * TAU * reference * trace.times[index])
        coupling = lab[0, 1] * phasor.conjugate()
        matrix = np.array([[0, coupling], [coupling.conjugate(), f0-reference]])
    return matrix, np.array([2 * matrix[1, 0].real, 2 * matrix[1, 0].imag, -matrix[1, 1].real])

