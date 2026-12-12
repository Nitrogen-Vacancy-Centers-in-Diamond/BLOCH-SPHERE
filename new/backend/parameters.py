
import numpy as np


class SimulationParameters:

    def __init__(self, omega_L, omega_R, omega_MW, phase=0.0):

        # Angular frequencies (rad/microsecond)
        self.omega_L = omega_L
        self.omega_R = omega_R
        self.omega_MW = omega_MW

        # Microwave phase (radians)
        self.phase = phase

        # Angular detuning
        self.delta = omega_L - omega_MW

    @classmethod
    def from_physical(cls, D, gamma, B0, B1, f, phase=0.0):

        # Convert physical parameters to angular frequencies
        omega_L = 2 * np.pi * (D - gamma * B0)

        omega_R = 2 * np.pi * gamma * B1 / np.sqrt(2)

        omega_MW = 2 * np.pi * f

        return cls(
            omega_L,
            omega_R,
            omega_MW,
            phase
        )

    @classmethod
    def from_angular(cls, omega_L, omega_R, omega_MW, phase=0.0):

        return cls(
            omega_L,
            omega_R,
            omega_MW,
            phase
        )
