
import numpy as np
import simos as sos


class QuantumSystem:

    def __init__(self):

        # Initialize the effective spin-1/2 system
        spin = {"name": "S", "val": 0.5}
        self.system = sos.System([spin])

        # Spin operators
        self.Sx = self.system.Sx
        self.Sy = self.system.Sy
        self.Sz = self.system.Sz

        # Basis states
        self.psi_0 = sos.state(self.system, "S[-0.5]")
        self.psi_minus1 = sos.state(self.system, "S[0.5]")

        # Projection operators
        self.P0 = self.psi_0 * self.psi_0.dag()
        self.Pminus1 = self.psi_minus1 * self.psi_minus1.dag()

    def initial_state(self, theta=0.0, phi=0.0):

        # Convert degrees to radians
        theta = np.deg2rad(theta)
        phi = np.deg2rad(phi)

        # Probability amplitudes
        alpha = np.cos(theta / 2)
        beta = np.exp(1j * phi) * np.sin(theta / 2)

        # Construct the initial quantum state
        psi = alpha * self.psi_0 + beta * self.psi_minus1

        return psi
