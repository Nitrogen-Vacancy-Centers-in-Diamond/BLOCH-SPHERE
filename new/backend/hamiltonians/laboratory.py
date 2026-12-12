import numpy as np


class LaboratoryHamiltonian:

    def __init__(self, qs, p):

        self.qs = qs
        self.p = p

        # Static Hamiltonian
        self.H0 = p.omega_L * qs.Pminus1

        # Microwave interaction operator
        self.H1 = 2 * p.omega_R * qs.Sx

    def coefficient(self, t):

        return np.cos(
            self.p.omega_MW * t + self.p.phase
        )

    def hamiltonian(self, t):

        return self.H0 + self.coefficient(t) * self.H1
