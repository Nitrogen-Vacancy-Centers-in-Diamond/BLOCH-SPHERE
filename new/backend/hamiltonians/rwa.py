import numpy as np


class RWAHamiltonian:

    def __init__(self, qs, p):

        self.qs = qs
        self.p = p

        # Time-independent Hamiltonian
        self.H0 = (
            p.delta * qs.Pminus1
            + p.omega_R * np.cos(p.phase) * qs.Sx
            - p.omega_R * np.sin(p.phase) * qs.Sy
        )

    def hamiltonian(self, t=0.0):

        return self.H0
