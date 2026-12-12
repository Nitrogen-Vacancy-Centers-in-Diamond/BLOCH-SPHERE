import numpy as np

from quantum.initialization import QuantumSystem
from quantum.observables import Observables


ATOL = 1e-10


# ==========================================
# Spin expectation values
# ==========================================

def test_spin_expectations():
    qs = QuantumSystem()
    obs = Observables(qs)

    cases = [
        (0, 0, [0, 0, 0.5]),
        (180, 0, [0, 0, -0.5]),
        (90, 0, [0.5, 0, 0]),
        (90, 180, [-0.5, 0, 0]),
        (90, 90, [0, 0.5, 0]),
        (90, 270, [0, -0.5, 0])
    ]

    for theta, phi, expected in cases:

        psi = qs.initial_state(theta, phi)

        actual = obs.spin_expectations(psi)

        np.testing.assert_allclose(
            actual,
            expected,
            atol=ATOL,
            rtol=0
        )


# ==========================================
# Bloch vector
# ==========================================

def test_bloch_vector():
    qs = QuantumSystem()
    obs = Observables(qs)

    cases = [
        (0, 0, [0, 0, 1]),
        (180, 0, [0, 0, -1]),
        (90, 0, [1, 0, 0]),
        (90, 180, [-1, 0, 0]),
        (90, 90, [0, 1, 0]),
        (90, 270, [0, -1, 0])
    ]

    for theta, phi, expected in cases:

        psi = qs.initial_state(theta, phi)

        r = obs.bloch_vector(psi)

        actual = [r["x"], r["y"], r["z"]]

        np.testing.assert_allclose(
            actual,
            expected,
            atol=ATOL,
            rtol=0
        )


# ==========================================
# Population validation
# ==========================================

def test_basis_state_populations():
    qs = QuantumSystem()
    obs = Observables(qs)

    populations_0 = obs.populations(qs.psi_0)

    populations_1 = obs.populations(qs.psi_minus1)

    np.testing.assert_allclose(
        [populations_0["p0"], populations_0["p1"]],
        [1, 0],
        atol=ATOL,
        rtol=0
    )

    np.testing.assert_allclose(
        [populations_1["p0"], populations_1["p1"]],
        [0, 1],
        atol=ATOL,
        rtol=0
    )


def test_superposition_populations():
    qs = QuantumSystem()
    obs = Observables(qs)

    theta_values = np.linspace(0, 180, 19)
    phi_values = np.linspace(0, 360, 37)

    for theta in theta_values:
        for phi in phi_values:

            psi = qs.initial_state(theta, phi)

            populations = obs.populations(psi)

            theta_rad = np.deg2rad(theta)

            expected_p0 = np.cos(theta_rad / 2) ** 2
            expected_p1 = np.sin(theta_rad / 2) ** 2

            np.testing.assert_allclose(
                [
                    populations["p0"],
                    populations["p1"]
                ],
                [expected_p0, expected_p1],
                atol=ATOL,
                rtol=0
            )


def test_population_conservation():
    qs = QuantumSystem()
    obs = Observables(qs)

    theta_values = np.linspace(0, 180, 19)
    phi_values = np.linspace(0, 360, 37)

    for theta in theta_values:
        for phi in phi_values:

            psi = qs.initial_state(theta, phi)

            populations = obs.populations(psi)

            p0 = populations["p0"]
            p1 = populations["p1"]

            np.testing.assert_allclose(
                p0 + p1,
                1,
                atol=ATOL,
                rtol=0
            )

            assert -ATOL <= p0 <= 1 + ATOL
            assert -ATOL <= p1 <= 1 + ATOL


# ==========================================
# Normalization
# ==========================================

def test_state_normalization():
    qs = QuantumSystem()
    obs = Observables(qs)

    theta_values = np.linspace(0, 180, 19)
    phi_values = np.linspace(0, 360, 37)

    for theta in theta_values:
        for phi in phi_values:

            psi = qs.initial_state(theta, phi)

            norm = obs.normalization(psi)

            np.testing.assert_allclose(
                norm,
                1,
                atol=ATOL,
                rtol=0
            )


def test_unnormalized_state_detection():
    qs = QuantumSystem()
    obs = Observables(qs)

    psi = qs.initial_state(60, 30)

    psi_unnormalized = 2 * psi

    norm = obs.normalization(
        psi_unnormalized
    )

    np.testing.assert_allclose(
        norm,
        4,
        atol=ATOL,
        rtol=0
    )


# ==========================================
# Bloch sphere consistency
# ==========================================

def test_bloch_vector_length():
    qs = QuantumSystem()
    obs = Observables(qs)

    theta_values = np.linspace(0, 180, 19)
    phi_values = np.linspace(0, 360, 37)

    for theta in theta_values:
        for phi in phi_values:

            psi = qs.initial_state(theta, phi)

            r = obs.bloch_vector(psi)

            length = np.linalg.norm([
                r["x"],
                r["y"],
                r["z"]
            ])

            np.testing.assert_allclose(
                length,
                1,
                atol=ATOL,
                rtol=0
            )


def test_population_bloch_consistency():
    qs = QuantumSystem()
    obs = Observables(qs)

    theta_values = np.linspace(0, 180, 19)
    phi_values = np.linspace(0, 360, 37)

    for theta in theta_values:
        for phi in phi_values:

            psi = qs.initial_state(theta, phi)

            r = obs.bloch_vector(psi)
            populations = obs.populations(psi)

            expected_z = (
                populations["p0"]
                - populations["p1"]
            )

            np.testing.assert_allclose(
                r["z"],
                expected_z,
                atol=ATOL,
                rtol=0
            )


# ==========================================
# Complete observables extraction
# ==========================================

def test_complete_observables_extraction():
    qs = QuantumSystem()
    obs = Observables(qs)

    psi = qs.initial_state(60, 30)

    data = obs.extract(psi)

    expected = {
        "x": 0.75,
        "y": np.sqrt(3) / 4,
        "z": 0.5,
        "p0": 0.75,
        "p1": 0.25,
        "norm": 1.0
    }

    assert set(data.keys()) == set(expected.keys())

    for key, value in expected.items():

        assert isinstance(data[key], float)

        np.testing.assert_allclose(
            data[key],
            value,
            atol=ATOL,
            rtol=0
        )