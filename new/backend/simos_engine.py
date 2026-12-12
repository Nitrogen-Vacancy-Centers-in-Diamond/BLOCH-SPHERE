import numpy as np
import simos as sos
from torch import mode

from quantum.initialization import QuantumSystem
from quantum.observables import Observables

from hamiltonians.laboratory import LaboratoryHamiltonian
from hamiltonians.exact_rotating import ExactRotatingHamiltonian
from hamiltonians.rwa import RWAHamiltonian


class SimOSEngine:

    def __init__(self):

        self.MAX_INTEGRATION_STEPS = 1_000_000

        self.qs = QuantumSystem()
        self.obs = Observables(self.qs)


    def select_hamiltonian(self, mode, p):

        if mode == "lab":
            return LaboratoryHamiltonian(self.qs, p)

        elif mode == "exact":
            return ExactRotatingHamiltonian(self.qs, p)

        elif mode == "rwa":
            return RWAHamiltonian(self.qs, p)

        else:
            raise ValueError(f"Unknown Hamiltonian mode: {mode}")
        

    def frequency_bound(self, mode, p):

        if mode == "lab":

            return max(
                abs(p.omega_MW),
                np.hypot(p.omega_L, 2 * p.omega_R)
            )

        elif mode == "exact":

            return max(
                2 * abs(p.omega_MW),
                np.hypot(p.delta, 2 * p.omega_R)
            )

        elif mode == "rwa":

            return np.hypot(p.delta, p.omega_R)

        else:

            raise ValueError(f"Unknown Hamiltonian mode: {mode}")

    def default_steps_per_cycle(self, mode):
        if mode == "lab":
            return 200

        elif mode == "exact":
            return 50

        elif mode == "rwa":
            return None

        else:
            raise ValueError(f"Unknown Hamiltonian mode: {mode}")



    def calculate_time_step(self, mode, p, steps_per_cycle):

        if steps_per_cycle <= 0:
            raise ValueError("steps_per_cycle must be positive")

        omega_max = self.frequency_bound(mode, p)

        if omega_max == 0:
            return np.inf

        period = 2 * np.pi / omega_max

        dt = period / steps_per_cycle

        return dt

    def calculate_total_steps(self, times, dt_max):

        durations = np.diff(times)

        total_steps = sum(
            max(1, int(np.ceil(duration / dt_max)))
            for duration in durations
            if duration > 0
        )

        return total_steps


    def propagate_static(self, H, psi_initial, t): #RWA

        return sos.evol(
            H, t, psi_initial,
            wallclock=None
        )



    def propagate_dynamic(self, mode, ham, psi_initial, dt, times):

        if mode == "lab":

            operators = [ham.H1]

            coefficients = [
                ham.coefficient(times)
            ]

        elif mode == "exact":

            operators = [ham.Hx, ham.Hy]

            coefficients = [
                ham.coefficient_x(times),
                ham.coefficient_y(times)
            ]

        else:
            raise ValueError(f"Unknown dynamic mode: {mode}")

        return sos.prop(
            ham.H0,
            dt,
            psi_initial,
            H1=operators,
            carr1=coefficients,
            engine="cpu",
            wallclock=None
        )


    def simulate(self, mode, p, total_time,
                 theta=0.0, phi=0.0,
                 steps_per_cycle=None,
                 output_points=500):

        if total_time < 0:
            raise ValueError("Time must be nonnegative")

        if output_points < 2:
            raise ValueError("At least two output points are required")

        ham = self.select_hamiltonian(mode, p)

        psi_initial = self.qs.initial_state(theta, phi)

        times = np.linspace(
            0, total_time, output_points
        )

        results = []
        if mode == "rwa":

            for t in times:

                psi = self.propagate_static(
                    ham.H0, psi_initial, t
                )

                data = self.obs.extract(psi)

                results.append({
                    "t": float(t),
                    **data
                })

        else:

            psi = psi_initial

            if steps_per_cycle is None:
                steps_per_cycle = self.default_steps_per_cycle(mode)

            dt_max = self.calculate_time_step(
                mode, p, steps_per_cycle
            )


            total_steps = self.calculate_total_steps(
            times, dt_max
            )

            if total_steps > self.MAX_INTEGRATION_STEPS:
                raise ValueError(
                    f"Simulation requires {total_steps:,} "
                    f"integration steps. Maximum allowed is "
                    f"{self.MAX_INTEGRATION_STEPS:,}."
                )
    
            results.append({
                "t": float(times[0]),
                **self.obs.extract(psi)
            })

            for i in range(1, len(times)):

                start_time = times[i - 1]

                duration = times[i] - start_time

                if duration > 0:

                    M = max(1, int(np.ceil(duration / dt_max)))

                    dt = duration / M

                    integration_times = (
                        start_time
                        + (np.arange(M) + 0.5) * dt
                    )

                    psi = self.propagate_dynamic(
                        mode,
                        ham,
                        psi,
                        dt,
                        integration_times
                    )

                data = self.obs.extract(psi)

                results.append({
                    "t": float(times[i]),
                    **data
                })
        return results
