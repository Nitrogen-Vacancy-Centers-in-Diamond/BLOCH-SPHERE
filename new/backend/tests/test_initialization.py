import numpy as np
from quantum.initialization import QuantumSystem


def test_spin_operators():
    qs = QuantumSystem()

    expected_sx = np.array([
        [0, 0.5],
        [0.5, 0]
    ])

    expected_sy = np.array([
        [0, -0.5j],
        [0.5j, 0]
    ])

    expected_sz = np.array([
        [0.5, 0],
        [0, -0.5]
    ])

    np.testing.assert_allclose(
        qs.Sx.full(), expected_sx, atol=1e-10
    )

    np.testing.assert_allclose(
        qs.Sy.full(), expected_sy, atol=1e-10
    )

    np.testing.assert_allclose(
        qs.Sz.full(), expected_sz, atol=1e-10
    )


def test_spin_commutation_relations():
    qs = QuantumSystem()

    sx = qs.Sx.full()
    sy = qs.Sy.full()
    sz = qs.Sz.full()

    np.testing.assert_allclose(
        sx @ sy - sy @ sx,
        1j * sz,
        atol=1e-10
    )

    np.testing.assert_allclose(
        sy @ sz - sz @ sy,
        1j * sx,
        atol=1e-10
    )

    np.testing.assert_allclose(
        sz @ sx - sx @ sz,
        1j * sy,
        atol=1e-10
    )

def test_basis_states():
    qs = QuantumSystem()

    psi_0 = qs.psi_0.full()
    psi_minus1 = qs.psi_minus1.full()

    expected_0 = np.array([
        [1],
        [0]
    ])

    expected_minus1 = np.array([
        [0],
        [1]
    ])

    np.testing.assert_allclose(
        psi_0, expected_0, atol=1e-10
    )

    np.testing.assert_allclose(
        psi_minus1, expected_minus1, atol=1e-10
    )

    np.testing.assert_allclose(
        psi_0.conj().T @ psi_minus1,
        0,
        atol=1e-10
    )

    np.testing.assert_allclose(
        psi_0.conj().T @ psi_0,
        1,
        atol=1e-10
    )

    np.testing.assert_allclose(
        psi_minus1.conj().T @ psi_minus1,
        1,
        atol=1e-10
    )

def test_initial_state():
    qs = QuantumSystem()

    a = 1 / np.sqrt(2)

    cases = [
        (0, 0, [[1], [0]]),
        (180, 0, [[0], [1]]),
        (90, 0, [[a], [a]]),
        (90, 180, [[a], [-a]]),
        (90, 90, [[a], [1j * a]]),
        (90, 270, [[a], [-1j * a]])
    ]

    for theta, phi, expected in cases:

        psi = qs.initial_state(theta, phi)

        np.testing.assert_allclose(
            psi.full(),
            np.array(expected),
            atol=1e-10,
            rtol=0
        )

def test_state_normalization():
    qs = QuantumSystem()

    theta_values = np.linspace(0, 180, 19)
    phi_values = np.linspace(0, 360, 37)

    for theta in theta_values:
        for phi in phi_values:

            psi = qs.initial_state(theta, phi).full()

            norm_squared = psi.conj().T @ psi

            np.testing.assert_allclose(
                norm_squared,
                1,
                atol=1e-10,
                rtol=0
            )
def test_projection_operators():
    qs = QuantumSystem()

    p0 = qs.P0.full()
    p1 = qs.Pminus1.full()

    expected_p0 = np.array([
        [1, 0],
        [0, 0]
    ])

    expected_p1 = np.array([
        [0, 0],
        [0, 1]
    ])

    # Correct matrix representation
    np.testing.assert_allclose(
        p0, expected_p0, atol=1e-10, rtol=0
    )

    np.testing.assert_allclose(
        p1, expected_p1, atol=1e-10, rtol=0
    )

    # Hermiticity and idempotence
    for p in [p0, p1]:

        np.testing.assert_allclose(
            p.conj().T, p, atol=1e-10, rtol=0
        )

        np.testing.assert_allclose(
            p @ p, p, atol=1e-10, rtol=0
        )

    # Orthogonality
    np.testing.assert_allclose(
        p0 @ p1,
        np.zeros((2, 2)),
        atol=1e-10,
        rtol=0
    )

    # Completeness
    np.testing.assert_allclose(
        p0 + p1,
        np.eye(2),
        atol=1e-10,
        rtol=0
    )