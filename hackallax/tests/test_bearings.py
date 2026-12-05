import math

import numpy as np
import pytest

from hackallax import bearings as br

W10K = 10_000 * math.pi / 30


def test_geometry_and_flags():
    b = br.BEARING_608
    assert b.dm == pytest.approx(15e-3)
    assert br.speed_factor(10_000) == pytest.approx(150_000)
    assert b.verified is False  # nothing was retrieved from the catalogue page
    assert b.limiting_speed["2RSH"] < b.limiting_speed["2Z"] < b.limiting_speed["open"]


def test_viscosity_fit_hits_both_points_and_falls_with_temperature():
    oil = br.OIL_VG22
    assert oil.nu(40) == pytest.approx(22, rel=1e-6)
    assert oil.nu(100) == pytest.approx(4.3, rel=1e-6)
    assert oil.nu(20) > oil.nu(40) > oil.nu(60)


@pytest.mark.parametrize("case", list(br.CASES))
@pytest.mark.parametrize("model", ["skf", "palmgren"])
def test_torque_increases_with_speed(case, model):
    t = [br.bearing_loss_breakdown(n * math.pi / 30, case, 100.0, model=model)["torque"]
         for n in (1_000, 3_000, 10_000)]
    p = [br.bearing_loss_breakdown(n * math.pi / 30, case, 100.0, model=model)["power"]
         for n in (1_000, 3_000, 10_000)]
    assert p[0] < p[1] < p[2]
    if case == "c":
        assert t[0] < t[1] < t[2]


def test_torque_increases_with_viscosity():
    lo = br.bearing_loss_torque(W10K, "c", 100.0, temp_C=60.0)
    hi = br.bearing_loss_torque(W10K, "c", 100.0, temp_C=20.0)
    assert hi > lo
    thin = br.bearing_loss_torque(W10K, "d", 100.0)
    thick = br.bearing_loss_torque(W10K, br.CASES["d"].__class__(
        **{**br.CASES["d"].__dict__, "lubricant": br.OIL_VG22}), 100.0)
    assert thick > thin


def test_seal_term_only_for_sealed_cases():
    for key, case in br.CASES.items():
        bd = br.bearing_loss_breakdown(W10K, key, 100.0)
        if case.sealed:
            assert bd["seal"] > 0
        else:
            assert bd["seal"] == 0
    a = br.bearing_loss_breakdown(W10K, "a", 100.0)["seal"]
    a1 = br.bearing_loss_breakdown(W10K, "a1", 100.0)["seal"]
    assert a1 == pytest.approx(a / 2)
    # SKF RSH: 0.028 * 12.1^2.25 + 2 ~ 9.6 N mm per bearing
    assert br.seal_moment_Nmm() == pytest.approx(9.6, abs=0.3)


def test_sealed_is_lossiest_and_dry_is_lowest():
    p = {k: br.bearing_loss_breakdown(W10K, k, 100.0)["power"] for k in br.CASES}
    assert p["a"] > p["a1"] > p["b"]
    assert p["d"] == min(p.values())


def test_skf_and_palmgren_agree_for_light_oil():
    s = br.bearing_loss_torque(W10K, "c", 100.0)
    p = br.bearing_loss_breakdown(W10K, "c", 100.0, model="palmgren")["torque"]
    assert 0.5 < s / p < 2.0


def test_petroff():
    b = br.Bushing()
    mu = b.lubricant.mu(30.0)
    expected = 2 * math.pi * mu * 0.004 ** 3 * 0.014 * W10K / 8e-6
    assert b.torque(W10K) == pytest.approx(expected)
    assert b.torque(2 * W10K) == pytest.approx(2 * b.torque(W10K))
    # bushing loses more than an oiled ball bearing at speed
    assert 2 * b.power(W10K) > br.bearing_loss_breakdown(W10K, "c", 100.0)["power"]


def test_loads():
    assert br.imbalance_force(1e-3, 0.1, W10K) == pytest.approx(110, rel=0.01)
    assert br.jet_force() == pytest.approx(0.030 * 466 * (1 + 0.5 * math.cos(math.radians(15))))
    assert br.jet_force() == pytest.approx(21, abs=0.5)
    # reactions balance the applied load
    loads = [br.PointLoad(-0.025, 100.0, 0.0), br.PointLoad(0.055, 50.0, 0.0)]
    ra, rb = br.shaft_reactions(0.0, 0.04, loads)
    # signed statics: A = 100*(1+25/40) - 50*(15/40), B = -100*25/40 + 50*55/40
    assert ra == pytest.approx(143.75) and rb == pytest.approx(6.25)
    # straddle mid-span splits evenly
    ra, rb = br.shaft_reactions(0.0, 0.04, [br.PointLoad(0.02, 100.0, 0.0)])
    assert ra == pytest.approx(50) and rb == pytest.approx(50)


def test_life_and_static():
    assert br.l10_hours(100.0, 10_000) > 1e4
    assert br.static_safety(137.0) == pytest.approx(10.0, rel=0.01)
    assert br.minimum_radial_load(20_000, 30) > br.minimum_radial_load(3_000, 30)


def test_spindown_recovers_constant_torque():
    I = 2e-4
    T = 0.02
    t = np.linspace(0, 5, 200)
    w = W10K - T / I * t
    om, Tm = br.torque_from_spindown(t, w * 30 / math.pi, I, deg=2)
    assert np.allclose(Tm, T, rtol=1e-6)
