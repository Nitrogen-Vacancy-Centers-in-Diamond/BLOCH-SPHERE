import numpy as np
import pytest

from simos_engine import SimOSEngine
from parameters import SimulationParameters


ATOL = 1e-10
PROPAGATION_ATOL = 1e-4


# ==========================================
# Helper functions
# ==========================================

def bloch_trajectory(results):
    return np.array([
        [r["x"], r["y"], r["z"]]
        for r in results
    ])


def physical_parameters():
    return SimulationParameters.from_physical(
        D=2870,
        gamma=2.8,
        B0=10,
        B1=0.1,
        f=2841,
        phase=0.3
    )


# ==========================================
# Analytical RWA validation
# ==========================================

def test_rwa_resonant_oscillation():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 1, 20
    )

    T = 2 * np.pi / p.omega_R

    results = e.simulate(
        "rwa", p, T,
        theta=0,
        phi=0,
        output_points=100
    )

    times = np.array([r["t"] for r in results])

    expected = np.column_stack([
        np.zeros_like(times),
        -np.sin(p.omega_R * times),
        np.cos(p.omega_R * times)
    ])

    np.testing.assert_allclose(
        bloch_trajectory(results),
        expected,
        atol=ATOL,
        rtol=0
    )

    expected_p1 = np.sin(
        p.omega_R * times / 2
    ) ** 2

    np.testing.assert_allclose(
        [r["p1"] for r in results],
        expected_p1,
        atol=ATOL,
        rtol=0
    )


def test_rwa_detuned_oscillation():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 1, 18
    )

    omega_eff = np.hypot(
        p.omega_R, p.delta
    )

    T = 2 * np.pi / omega_eff

    results = e.simulate(
        "rwa", p, T,
        theta=0,
        phi=0,
        output_points=100
    )

    times = np.array([r["t"] for r in results])

    expected_p1 = (
        p.omega_R ** 2 / omega_eff ** 2
    ) * np.sin(
        omega_eff * times / 2
    ) ** 2

    expected_x = (
        -p.omega_R * p.delta / omega_eff ** 2
    ) * (1 - np.cos(omega_eff * times))

    expected_y = (
        -p.omega_R / omega_eff
    ) * np.sin(omega_eff * times)

    expected_z = 1 - 2 * expected_p1

    expected = np.column_stack([
        expected_x,
        expected_y,
        expected_z
    ])

    np.testing.assert_allclose(
        bloch_trajectory(results),
        expected,
        atol=ATOL,
        rtol=0
    )

    np.testing.assert_allclose(
        [r["p1"] for r in results],
        expected_p1,
        atol=ATOL,
        rtol=0
    )


# ==========================================
# Free precession
# ==========================================

def test_laboratory_free_precession():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 0, 18
    )

    T = 2 * np.pi / p.omega_L

    results = e.simulate(
        "lab", p, T,
        theta=90,
        phi=0,
        output_points=100
    )

    times = np.array([r["t"] for r in results])

    expected = np.column_stack([
        np.cos(p.omega_L * times),
        -np.sin(p.omega_L * times),
        np.zeros_like(times)
    ])

    np.testing.assert_allclose(
        bloch_trajectory(results),
        expected,
        atol=ATOL,
        rtol=0
    )


def test_exact_rotating_free_precession():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 0, 18
    )

    T = 2 * np.pi / abs(p.delta)

    results = e.simulate(
        "exact", p, T,
        theta=90,
        phi=0,
        output_points=100
    )

    times = np.array([r["t"] for r in results])

    expected = np.column_stack([
        np.cos(p.delta * times),
        -np.sin(p.delta * times),
        np.zeros_like(times)
    ])

    np.testing.assert_allclose(
        bloch_trajectory(results),
        expected,
        atol=ATOL,
        rtol=0
    )


# ==========================================
# Reference-frame equivalence
# ==========================================

def test_reference_frame_equivalence():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    lab = e.simulate(
        "lab", p, 1,
        theta=60,
        phi=30,
        steps_per_cycle=1000,
        output_points=100
    )

    exact = e.simulate(
        "exact", p, 1,
        theta=60,
        phi=30,
        steps_per_cycle=1000,
        output_points=100
    )

    times = np.array([r["t"] for r in lab])

    r_lab = bloch_trajectory(lab)
    r_exact = bloch_trajectory(exact)

    angle = p.omega_MW * times

    c = np.cos(angle)
    s = np.sin(angle)

    transformed = np.column_stack([
        c * r_lab[:, 0] - s * r_lab[:, 1],
        s * r_lab[:, 0] + c * r_lab[:, 1],
        r_lab[:, 2]
    ])

    errors = np.linalg.norm(
        transformed - r_exact,
        axis=1
    )

    assert np.max(errors) <= PROPAGATION_ATOL

    np.testing.assert_allclose(
        [r["p0"] for r in lab],
        [r["p0"] for r in exact],
        atol=PROPAGATION_ATOL,
        rtol=0
    )

    np.testing.assert_allclose(
        [r["p1"] for r in lab],
        [r["p1"] for r in exact],
        atol=PROPAGATION_ATOL,
        rtol=0
    )


# ==========================================
# Conservation and normalization
# ==========================================

def test_propagation_normalization():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    for mode in ["lab", "exact", "rwa"]:

        results = e.simulate(
            mode, p, 10,
            theta=60,
            phi=30,
            output_points=500
        )

        norms = np.array([
            r["norm"] for r in results
        ])

        populations = np.array([
            r["p0"] + r["p1"]
            for r in results
        ])

        bloch_lengths = np.linalg.norm(
            bloch_trajectory(results),
            axis=1
        )

        np.testing.assert_allclose(
            norms, 1,
            atol=ATOL, rtol=0
        )

        np.testing.assert_allclose(
            populations, 1,
            atol=ATOL, rtol=0
        )

        np.testing.assert_allclose(
            bloch_lengths, 1,
            atol=ATOL, rtol=0
        )


# ==========================================
# Edge cases
# ==========================================

def test_zero_duration():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    expected = np.array([
        0.75,
        np.sqrt(3) / 4,
        0.5
    ])

    for mode in ["lab", "exact", "rwa"]:

        results = e.simulate(
            mode, p, 0,
            theta=60,
            phi=30,
            output_points=3
        )

        assert len(results) == 3

        for r in results:

            assert r["t"] == 0

            np.testing.assert_allclose(
                [r["x"], r["y"], r["z"]],
                expected,
                atol=ATOL,
                rtol=0
            )


def test_single_integration_step():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 1, 18, phase=0.3
    )

    T = 0.001

    for mode in ["lab", "exact"]:

        dt_max = e.calculate_time_step(
            mode, p, 50
        )

        assert T <= dt_max

        results = e.simulate(
            mode, p, T,
            theta=60,
            phi=30,
            steps_per_cycle=50,
            output_points=2
        )

        assert len(results) == 2
        assert results[0]["t"] == 0
        assert results[-1]["t"] == T

        np.testing.assert_allclose(
            results[-1]["norm"],
            1,
            atol=ATOL,
            rtol=0
        )

        displacement = np.linalg.norm(
            bloch_trajectory(results)[1]
            - bloch_trajectory(results)[0]
        )

        assert displacement > 0


def test_output_point_count():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 1, 18
    )

    for mode in ["lab", "exact", "rwa"]:
        for K in [2, 5, 100, 500]:

            results = e.simulate(
                mode, p, 1,
                theta=60,
                phi=30,
                output_points=K
            )

            assert len(results) == K

            np.testing.assert_allclose(
                [r["t"] for r in results],
                np.linspace(0, 1, K),
                atol=ATOL,
                rtol=0
            )


# ==========================================
# Numerical resolution
# ==========================================

def test_default_steps_per_cycle():
    e = SimOSEngine()

    p = SimulationParameters.from_angular(
        20, 1, 18
    )

    assert e.default_steps_per_cycle("lab") == 200
    assert e.default_steps_per_cycle("exact") == 50
    assert e.default_steps_per_cycle("rwa") is None

    for mode, N in [("lab", 200), ("exact", 50)]:

        automatic = e.simulate(
            mode, p, 1,
            output_points=100
        )

        explicit = e.simulate(
            mode, p, 1,
            steps_per_cycle=N,
            output_points=100
        )

        np.testing.assert_allclose(
            bloch_trajectory(automatic),
            bloch_trajectory(explicit),
            atol=ATOL,
            rtol=0
        )


# ==========================================
# Computational limits
# ==========================================

def test_total_integration_steps():
    e = SimOSEngine()

    times = np.array([0, 0.25, 0.5, 0.75, 1])

    total_steps = e.calculate_total_steps(
        times, 0.1
    )

    assert total_steps == 12

    zero_steps = e.calculate_total_steps(
        np.linspace(0, 0, 500),
        0.001
    )

    assert zero_steps == 0


def test_normal_computational_workload():
    e = SimOSEngine()
    p = physical_parameters()

    results = e.simulate(
        "lab", p, 0.01
    )

    assert len(results) == 500


def test_excessive_laboratory_workload():
    e = SimOSEngine()
    p = physical_parameters()

    with pytest.raises(
        ValueError,
        match="integration steps"
    ):
        e.simulate("lab", p, 10)


def test_excessive_exact_workload():
    e = SimOSEngine()
    p = physical_parameters()

    with pytest.raises(
        ValueError,
        match="integration steps"
    ):
        e.simulate("exact", p, 10)


def test_rwa_computational_independence():
    e = SimOSEngine()
    p = physical_parameters()

    results = e.simulate(
        "rwa", p, 10
    )

    assert len(results) == 500

    np.testing.assert_allclose(
        [r["norm"] for r in results],
        1,
        atol=ATOL,
        rtol=0
    )