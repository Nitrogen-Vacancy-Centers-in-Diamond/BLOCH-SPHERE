
import numpy as np


class ExactRotatingHamiltonian:

    def __init__(self, qs, p):

        self.qs = qs
        self.p = p

        # Static Hamiltonian
        self.H0 = (
            p.delta * qs.Pminus1
            + p.omega_R * np.cos(p.phase) * qs.Sx
            - p.omega_R * np.sin(p.phase) * qs.Sy
        )

        # Counter-rotating interaction operators
        self.Hx = p.omega_R * qs.Sx
        self.Hy = p.omega_R * qs.Sy

    def coefficient_x(self, t):

        return np.cos(
            2 * self.p.omega_MW * t + self.p.phase
        )

    def coefficient_y(self, t):

        return np.sin(
            2 * self.p.omega_MW * t + self.p.phase
        )

    def hamiltonian(self, t):

        return (
            self.H0
            + self.coefficient_x(t) * self.Hx
            + self.coefficient_y(t) * self.Hy
        )
