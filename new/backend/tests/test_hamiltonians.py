import numpy as np

from quantum.initialization import QuantumSystem
from parameters import SimulationParameters

from hamiltonians.laboratory import LaboratoryHamiltonian
from hamiltonians.exact_rotating import ExactRotatingHamiltonian
from hamiltonians.rwa import RWAHamiltonian


ATOL = 1e-10


# ==========================================
# Laboratory-frame Hamiltonian
# ==========================================

def test_laboratory_static_component():
    qs = QuantumSystem()
    p = SimulationParameters.from_angular(20, 1, 18)

    ham = LaboratoryHamiltonian(qs, p)

    expected = np.array([
        [0, 0],
        [0, 20]
    ])

    np.testing.assert_allclose(
        ham.H0.full(),
        expected,
        atol=ATOL,
        rtol=0
    )


def test_laboratory_interaction_operator():
    qs = QuantumSystem()
    p = SimulationParameters.from_angular(20, 1, 18)

    ham = LaboratoryHamiltonian(qs, p)

    expected = np.array([
        [0, 1],
        [1, 0]
    ])

    np.testing.assert_allclose(
        ham.H1.full(),
        expected,
        atol=ATOL,
        rtol=0
    )


def test_laboratory_time_dependence():
    qs = QuantumSystem()
    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    ham = LaboratoryHamiltonian(qs, p)

    times = np.linspace(0, 1, 100)

    for t in times:

        coupling = p.omega_R * np.cos(
            p.omega_MW * t + p.phase
        )

        expected = np.array([
            [0, coupling],
            [coupling, p.omega_L]
        ])

        np.testing.assert_allclose(
            ham.hamiltonian(t).full(),
            expected,
            atol=ATOL,
            rtol=0
        )


# ==========================================
# Exact rotating-frame Hamiltonian
# ==========================================

def test_exact_rotating_static_component():
    qs = QuantumSystem()
    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    ham = ExactRotatingHamiltonian(qs, p)

    q = (p.omega_R / 2) * np.exp(1j * p.phase)

    expected = np.array([
        [0, q],
        [np.conj(q), p.delta]
    ])

    np.testing.assert_allclose(
        ham.H0.full(),
        expected,
        atol=ATOL,
        rtol=0
    )


def test_exact_rotating_interaction_operators():
    qs = QuantumSystem()
    p = SimulationParameters.from_angular(20, 1, 18)

    ham = ExactRotatingHamiltonian(qs, p)

    expected_hx = np.array([
        [0, 0.5],
        [0.5, 0]
    ])

    expected_hy = np.array([
        [0, -0.5j],
        [0.5j, 0]
    ])

    np.testing.assert_allclose(
        ham.Hx.full(),
        expected_hx,
        atol=ATOL,
        rtol=0
    )

    np.testing.assert_allclose(
        ham.Hy.full(),
        expected_hy,
        atol=ATOL,
        rtol=0
    )


def test_exact_rotating_time_dependence():
    qs = QuantumSystem()
    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    ham = ExactRotatingHamiltonian(qs, p)

    times = np.linspace(0, 1, 100)

    for t in times:

        q = (p.omega_R / 2) * (
            np.exp(1j * p.phase)
            + np.exp(
                -1j * (
                    2 * p.omega_MW * t + p.phase
                )
            )
        )

        expected = np.array([
            [0, q],
            [np.conj(q), p.delta]
        ])

        np.testing.assert_allclose(
            ham.hamiltonian(t).full(),
            expected,
            atol=ATOL,
            rtol=0
        )


# ==========================================
# RWA Hamiltonian
# ==========================================

def test_rwa_hamiltonian():
    qs = QuantumSystem()
    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    ham = RWAHamiltonian(qs, p)

    q = (p.omega_R / 2) * np.exp(1j * p.phase)

    expected = np.array([
        [0, q],
        [np.conj(q), p.delta]
    ])

    np.testing.assert_allclose(
        ham.hamiltonian().full(),
        expected,
        atol=ATOL,
        rtol=0
    )


def test_rwa_time_independence():
    qs = QuantumSystem()
    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    ham = RWAHamiltonian(qs, p)

    reference = ham.hamiltonian(0).full()

    times = np.linspace(0, 10, 100)

    for t in times:

        np.testing.assert_allclose(
            ham.hamiltonian(t).full(),
            reference,
            atol=ATOL,
            rtol=0
        )


def test_resonance_condition():
    qs = QuantumSystem()

    p = SimulationParameters.from_angular(
        20, 1, 20, phase=0
    )

    ham_exact = ExactRotatingHamiltonian(qs, p)
    ham_rwa = RWAHamiltonian(qs, p)

    expected = np.array([
        [0, 0.5],
        [0.5, 0]
    ])

    np.testing.assert_allclose(
        p.delta,
        0,
        atol=ATOL,
        rtol=0
    )

    np.testing.assert_allclose(
        ham_rwa.H0.full(),
        expected,
        atol=ATOL,
        rtol=0
    )

    np.testing.assert_allclose(
        ham_exact.H0.full(),
        expected,
        atol=ATOL,
        rtol=0
    )


# ==========================================
# General Hamiltonian validation
# ==========================================

def test_hamiltonian_hermiticity():
    qs = QuantumSystem()

    phases = [0, 0.3, np.pi / 2, np.pi]
    times = np.linspace(0, 1, 100)

    for phase in phases:

        p = SimulationParameters.from_angular(
            20, 1, 18, phase=phase
        )

        hamiltonians = [
            LaboratoryHamiltonian(qs, p),
            ExactRotatingHamiltonian(qs, p),
            RWAHamiltonian(qs, p)
        ]

        for ham in hamiltonians:
            for t in times:

                H = ham.hamiltonian(t).full()

                np.testing.assert_allclose(
                    H,
                    H.conj().T,
                    atol=ATOL,
                    rtol=0
                )


def test_rotating_frame_transformation():
    qs = QuantumSystem()

    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    ham_lab = LaboratoryHamiltonian(qs, p)
    ham_exact = ExactRotatingHamiltonian(qs, p)

    times = np.linspace(0, 1, 100)

    for t in times:

        R = np.array([
            [1, 0],
            [0, np.exp(1j * p.omega_MW * t)]
        ])

        correction = np.array([
            [0, 0],
            [0, -p.omega_MW]
        ])

        H_lab = ham_lab.hamiltonian(t).full()

        expected = (
            R @ H_lab @ R.conj().T
            + correction
        )

        np.testing.assert_allclose(
            ham_exact.hamiltonian(t).full(),
            expected,
            atol=ATOL,
            rtol=0
        )


def test_rwa_exact_static_consistency():
    qs = QuantumSystem()

    phases = [0, 0.3, np.pi / 2, np.pi]

    for phase in phases:

        p = SimulationParameters.from_angular(
            20, 1, 18, phase=phase
        )

        ham_exact = ExactRotatingHamiltonian(qs, p)
        ham_rwa = RWAHamiltonian(qs, p)

        np.testing.assert_allclose(
            ham_exact.H0.full(),
            ham_rwa.H0.full(),
            atol=ATOL,
            rtol=0
        )