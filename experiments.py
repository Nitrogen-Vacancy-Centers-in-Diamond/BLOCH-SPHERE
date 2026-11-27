"""Experiment definitions and explanatory material."""
from physics.model import Stage, calibration
import numpy as np

ENERGY, STATE, FREE, RESONANT, DETUNED, COMPARE, PULSE, RAMSEY, ECHO, CUSTOM = (
    "Energy levels", "Initial-state explorer", "Free evolution", "Resonant Rabi",
    "Detuned Rabi", "Microwave ON versus OFF", "Pulse control", "Ramsey interferometry",
    "Hahn spin echo", "Custom sequence",
)

LESSONS = {
    ENERGY: ("An axial field shifts the ±1 energies by ±γB₀. The simulation uses only the ground state and the −1 branch. The +1 branch shows the transition that the microwave should avoid.",
             "Sweep B₀ from 0 to 2 mT and watch the two transition frequencies separate by 112 MHz."),
    STATE: ("The polar angle sets P₀ = cos²(θ/2). The relative phase sets the azimuth on the sphere. At either pole one amplitude vanishes and the azimuth is undefined.",
            "Select +X and +Y. Compare the populations and the angle of the Bloch vector."),
    FREE: ("The Hamiltonian is diagonal. The |1⟩ amplitude accumulates phase while both populations stay fixed. The relative phase is φ(0) − 2πΔt in the rotating frame and φ(0) − 2πf₀t in the laboratory.",
           "Prepare +Y. Set the reference to f₀ and compare the rotating and laboratory views."),
    RESONANT: ("The RWA rotation axis lies in the XY plane. Microwave phase determines its direction and amplitude sets the rotation rate. A state along the axis is an eigenstate and stays at the same Bloch position.",
               "Prepare |0⟩ and rotate the microwave phase to 90°. Prepare +Y to see a stationary Bloch vector."),
    DETUNED: ("The diagonal term tilts the rotation axis away from the equator. For |0⟩, maximum transfer is Ω²/(Ω² + Δ²). Compare the numerical curve with the analytical RWA prediction.",
              "Raise |Δ| while holding B₁ fixed. Watch the tilt increase and the Rabi oscillation contrast drop."),
    COMPARE: ("With the microwave off, the Bloch vector precesses about Z and its azimuth changes linearly. With the microwave on, the RWA state rotates at constant angular speed about a tilted axis. Its projected azimuth can change nonlinearly.",
              "Start at +Y and compare the phase traces. Try setting Δ to zero."),
    PULSE: ("On resonance, the turn angle is 2π times the time integral of Ω(t). The pulse phase sets its axis. During the idle interval the state precesses around Z. Detuning tilts the axis during the pulse.",
            "Apply a resonant π/2 pulse and add a free interval. Change from square to sine-squared and recalibrate."),
    RAMSEY: ("The first π/2 pulse creates a superposition from |0⟩. The free interval accumulates −2πΔτ and the readout pulse converts phase into population. Finite pulses evolve under both drive and detuning.",
             "Sweep τ with Δ = 2 MHz, then change the readout phase by 90° to shift the fringe."),
    ECHO: ("An ideal π pulse reverses the sign of subsequent static phase accumulation in the toggling frame. Equal idle intervals then cancel the static phase. Finite detuned pulses and unequal intervals can leave residual phase.",
           "Compare equal and unequal idle intervals at small detuning. Compare with Ramsey at equal total idle time."),
    CUSTOM: ("Each row starts from the previous final state. The interaction uses a single phase reference, with phase accumulated continuously across carrier changes. The diagonal RWA term is fixed by the reference frequency.",
             "Load Ramsey, duplicate a free interval, and change its duration to shift the measurement."),
}


def interferometer(first, middle, last, tau1, tau2, carrier):
    free = lambda name, duration: Stage(name, duration, frequency=carrier, on=False)
    stages = [first]
    if tau1 > 0:
        stages.append(free("Free evolution 1", tau1))
    if middle is not None:
        stages.append(middle)
        if tau2 > 0:
            stages.append(free("Free evolution 2", tau2))
    return (*stages, last)


def preset_sequence(preset, amplitude, carrier):
    def pulse(name, angle):
        duration = calibration(angle, amplitude)
        return Stage(name, duration if np.isfinite(duration) else .1, amplitude, 0, carrier)
    first = pulse("Preparation π/2", np.pi/2)
    last = pulse("Readout π/2", np.pi/2)
    if preset == "Single pulse":
        return (first,)
    return interferometer(first, pulse("Refocusing π", np.pi) if preset == "Hahn echo" else None,
                          last, .2, .2, carrier)

