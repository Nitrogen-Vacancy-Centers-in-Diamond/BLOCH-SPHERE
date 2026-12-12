
import numpy as np
import simos as sos


class Observables:

    def __init__(self, qs):

        self.qs = qs

    def spin_expectations(self, psi):

        sx = sos.expect(self.qs.Sx, psi)
        sy = sos.expect(self.qs.Sy, psi)
        sz = sos.expect(self.qs.Sz, psi)

        return float(sx), float(sy), float(sz)

    def bloch_vector(self, psi):

        sx, sy, sz = self.spin_expectations(psi)

        return {
            "x": 2 * sx,
            "y": 2 * sy,
            "z": 2 * sz
        }

    def populations(self, psi):

        p0 = sos.expect(self.qs.P0, psi)
        p1 = sos.expect(self.qs.Pminus1, psi)

        return {
            "p0": float(p0),
            "p1": float(p1)
        }

    def normalization(self, psi):

        return float(
            sos.expect(self.qs.system.id, psi)
        )

    def extract(self, psi):

        return {
            **self.bloch_vector(psi),
            **self.populations(psi),
            "norm": self.normalization(psi)
        }
