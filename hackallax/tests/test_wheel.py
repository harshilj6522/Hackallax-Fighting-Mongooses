import math
from dataclasses import replace

import numpy as np
import pytest

from hackallax import wheel
from hackallax.config import load_config
from hackallax.gas import rpm_to_rad_s


@pytest.fixture
def pelton():
    return load_config().wheel


@pytest.fixture
def turgo(pelton):
    return replace(pelton, type="turgo")


def test_pelton_efficiency_formula(pelton):
    for x in (0.1, 0.21, 0.5, 0.8):
        expected = 2 * x * (1 - x) * (1 + 0.5 * math.cos(math.radians(15)))
        assert wheel.wheel_efficiency(x, pelton) == pytest.approx(expected, rel=1e-12)


def test_pelton_notes_start_point(pelton):
    # notes: 9,600 rpm, 200 mm, rim 100 m/s, U/c 0.21, eta ~0.51
    om = rpm_to_rad_s(9600)
    U = om * 0.1
    assert U == pytest.approx(100.5, abs=0.1)
    eta = wheel.wheel_efficiency(U / 466, pelton)
    assert eta == pytest.approx(0.50, abs=0.015)
    P = wheel.wheel_power(om, 0.030, 466, pelton)
    assert P == pytest.approx(eta * 0.5 * 0.030 * 466**2, rel=1e-9)


def test_torque_matches_momentum(pelton):
    om, mdot, c = 500.0, 0.02, 400.0
    U = om * 0.1
    T = wheel.wheel_torque(om, mdot, c, pelton)
    assert T == pytest.approx(mdot * (c - U) * (1 + 0.5 * math.cos(math.radians(15))) * 0.1)


def test_pelton_optimum_and_runaway(pelton):
    U, eta = wheel.optimal_speed(466, pelton)
    assert U == pytest.approx(233, abs=0.1)
    assert eta == pytest.approx(0.5 * (1 + 0.5 * math.cos(math.radians(15))), rel=1e-6)
    assert wheel.runaway_speed(466, pelton) == pytest.approx(466, rel=1e-6)
    assert wheel.wheel_torque(466 / 0.1 * 1.1, 0.03, 466, pelton) < 0


def test_k_callable_and_capture(pelton):
    eta_c = wheel.wheel_efficiency(0.3, pelton, k=lambda w: 0.5 + 0 * w)
    assert eta_c == pytest.approx(wheel.wheel_efficiency(0.3, pelton))
    assert wheel.wheel_efficiency(0.3, pelton, capture=0.9) == pytest.approx(0.9 * eta_c)
    assert wheel.wheel_efficiency(0.3, pelton, capture=lambda x: 1 - x) == pytest.approx(0.7 * eta_c)


def test_arrays(pelton):
    x = np.linspace(0, 1, 5)
    assert wheel.wheel_efficiency(x, pelton).shape == (5,)


def test_turgo_inlet_angles_from_notes():
    for U, b in ((100, 25.3), (60, 22.9), (33, 21.5)):
        assert wheel.turgo_inlet_angle(U, 466, 20) == pytest.approx(b, abs=0.05)


def test_turgo_triangle_and_thrust(turgo):
    tri = wheel.velocity_triangle(100.0, 466.0, turgo)
    assert tri.beta1_deg == pytest.approx(25.3, abs=0.05)
    assert tri.delta_cu == pytest.approx(tri.c_u1 - tri.c_u2)
    # inlet axial momentum mdot c sin20 ~ 4.8 N (notes ~5 N); net is lower because of exit axial flow
    inlet = 0.03 * 466 * math.sin(math.radians(20))
    assert inlet == pytest.approx(4.8, abs=0.1)
    F = wheel.axial_thrust(100 / 0.1, 0.03, 466, turgo)
    assert 0 < F < inlet
    eta = wheel.wheel_efficiency(100 / 466, turgo, blade_inlet_deg=None)
    assert eta == pytest.approx(tri.efficiency)


def test_turgo_incidence(turgo):
    matched = wheel.wheel_efficiency(0.3, turgo, blade_inlet_deg=None)
    off = wheel.wheel_efficiency(0.3, turgo, blade_inlet_deg=10.0)
    assert off < matched
    b1 = wheel.turgo_inlet_angle(0.3 * 466, 466)
    assert wheel.wheel_efficiency(0.3, turgo, blade_inlet_deg=float(b1)) == pytest.approx(matched)
    U, eta = wheel.optimal_speed(466, turgo, blade_inlet_deg=24.0)
    assert 0.4 < U / 466 < 0.55 and 0.6 < eta < 0.75
    Ur = wheel.runaway_speed(466, turgo, blade_inlet_deg=24.0)
    assert 0.8 * 466 < Ur < 1.05 * 466
    assert abs(wheel.wheel_torque(Ur / 0.1, 0.03, 466, turgo, blade_inlet_deg=24.0)) < 1e-6


def test_compromise_angle():
    b = wheel.compromise_turgo_inlet_angle([100, 60, 33], [466] * 3, [1400, 490, 150])
    assert 22.9 < b < 25.3
    assert wheel.compromise_turgo_inlet_angle([60], [466]) == pytest.approx(22.9, abs=0.05)
    eq = wheel.compromise_turgo_inlet_angle([100, 33], [466, 466])
    # equal weights: below the plain mean (23.4) because the low-U point has the larger w1
    assert 21.5 < eq < 23.4


def test_pelton_exit_triangle(pelton):
    tri = wheel.velocity_triangle(100.0, 466.0, pelton)
    assert tri.w2 == pytest.approx(0.5 * 366)
    assert tri.c_u2 == pytest.approx(100 - 183 * math.cos(math.radians(15)))
    assert tri.exit_abs_angle_deg > 90  # exhaust goes back toward the nozzle at low U/c


def test_plot(pelton):
    import matplotlib
    matplotlib.use("Agg")
    ax = wheel.plot_velocity_triangles(wheel.velocity_triangle(100.0, 466.0, pelton))
    assert ax is not None


def test_bad_type(pelton):
    with pytest.raises(ValueError):
        wheel.wheel_torque(100, 0.03, 466, replace(pelton, type="francis"))
