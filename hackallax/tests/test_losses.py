import math

import pytest

from hackallax import gas, losses as L


W_START = gas.rpm_to_rad_s(9600)


def test_regime_I_matches_couette():
    # Couette in both gaps: M_total = pi mu omega r^4 / s, which fixes the both-face convention.
    T, r, s, omega = 293.15, 0.05, 0.5e-3, 1.0
    rho, mu, nu = L.air_props(T)
    Re = L.disc_reynolds(omega, r, nu)
    cm, regime = L.cm_enclosed(Re, s / r)
    assert regime == "I"
    M = 0.5 * cm * rho * omega**2 * r**5
    assert M == pytest.approx(math.pi * mu * omega * r**4 / s, rel=1e-9)


def test_enclosed_regimes_continuous_and_labelled():
    G = 0.05
    for Re in [1e2, 1e3, 1e4, 1e5, 1e6, 1e7]:
        lo, _ = L.cm_enclosed(Re * 0.999, G)
        hi, _ = L.cm_enclosed(Re * 1.001, G)
        assert hi == pytest.approx(lo, rel=5e-3)
    assert L.cm_enclosed(1e3, 0.02)[1] == "I"
    assert L.cm_enclosed(1e7, 0.2)[1] == "IV"
    assert L.cm_enclosed(5e5, 0.03)[1] == "III"


def test_free_disc_constants_and_continuity():
    assert L.cm_free(1e6)[0] == pytest.approx(0.146 * 1e6**-0.2)
    assert L.cm_free(1e3)[0] == pytest.approx(3.87 * 1e3**-0.5)
    Re_x = (3.87 / 0.146) ** (1 / 0.3)
    assert L.cm_free(Re_x * 0.999)[0] == pytest.approx(L.cm_free(Re_x * 1.001)[0], rel=1e-3)


def test_housing_reduces_disc_windage_at_wheel_conditions():
    free = L.disc_windage(W_START, 0.092, None)
    enc = L.disc_windage(W_START, 0.092, 10e-3)
    assert free["regime"] == "free-turbulent" and enc["regime"] == "IV"
    assert enc["power"] < 0.7 * free["power"]
    assert 20 < free["power"] < 80     # tens of watts, both faces


def test_disc_windage_scaling_turbulent():
    # M ~ omega^1.8 r^4.6 for turbulent free disc -> P ~ omega^2.8
    p1 = L.disc_windage(1000.0, 0.1)["power"]
    p2 = L.disc_windage(2000.0, 0.1)["power"]
    assert p2 / p1 == pytest.approx(2**2.8, rel=1e-6)
    m1 = L.disc_windage(1000.0, 0.1)["torque"]
    m2 = L.disc_windage(1000.0, 0.2)["torque"]
    assert m2 / m1 == pytest.approx(2**4.6, rel=1e-6)


def test_cold_air_is_denser_more_windage():
    assert L.disc_windage(W_START, 0.09, 0.01, T=230)["power"] > L.disc_windage(W_START, 0.09, 0.01)["power"]


def test_bucket_windage_scaling():
    a = L.bucket_windage(1000.0, 0.1, 30, 0.027, 0.016)
    b = L.bucket_windage(2000.0, 0.1, 30, 0.027, 0.016)
    assert b["power"] / a["power"] == pytest.approx(8.0)
    c = L.bucket_windage(1000.0, 0.1, 30, 0.054, 0.016)
    assert c["power"] / a["power"] == pytest.approx(2.0)
    s = L.bucket_windage(1000.0, 0.1, 30, 0.027, 0.016, shroud=True)
    assert s["power"] < a["power"]
    lo, hi = (L.bucket_windage(1000.0, 0.1, 30, 0.027, 0.016, cd=x)["power"] for x in ("low", "high"))
    assert lo < a["power"] < hi
    assert a["torque"] == pytest.approx(a["power"] / 1000.0)


def test_energy_split_sums_to_jet_power():
    mdot, c, U, k, beta = 0.03, 466.0, 100.0, 0.5, 15.0
    c2, _, _ = L.exit_velocity(c, U, k, beta)
    work = L.bucket_work(mdot, c, U, k, beta)
    fric = 0.5 * mdot * (1 - k**2) * (c - U) ** 2
    assert work + fric + 0.5 * mdot * c2**2 == pytest.approx(0.5 * mdot * c * c, rel=1e-12)


def test_leaving_loss_minimum_near_half_for_ideal_bucket():
    # k = 1, beta = 0: leaving loss vanishes at U/c = 0.5
    c = 400.0
    c2, _, _ = L.exit_velocity(c, 0.5 * c, 1.0, 0.0)
    assert c2 == pytest.approx(0.0, abs=1e-9)


def test_relative_mach_supersonic_at_start():
    M0 = L.relative_mach(466.0, 100.5, 293.0)
    M30 = L.relative_mach(358.0, 32.5, 242.0)
    assert 1.2 < M0 < 1.5
    assert M30 > 1.0
    assert L.normal_shock_k(1.0) == 1.0
    assert 0.95 < L.normal_shock_k(1.34) < 1.0
    assert L.normal_shock_k(2.0) < L.normal_shock_k(1.5)


def test_bucket_k_improves_with_finish_and_matches_design_guess():
    kw = dict(c=466.0, U=100.0, T0=293.0)
    ks = [L.bucket_k(L.ROUGHNESS[n], **kw)["k"] for n in
          ("fdm_0.2mm_layers", "sls_pa12", "sanded_or_vapour_smoothed", "coated_polished")]
    assert ks == sorted(ks)
    assert 0.45 < ks[0] < 0.6


def test_jet_entrainment_small_inside_core():
    e = L.jet_entrainment(2.0, 466.0, 293.0)
    assert e["centreline_ratio"] == 1.0
    assert 0.0 < e["e"] < 0.1
    assert L.jet_entrainment(4.0, 466.0, 293.0)["e"] == pytest.approx(2 * e["e"])


def test_misalignment_and_miss():
    base = L.jet_losses(100.0, 0.03, 466.0, 0.5, 15.0, 293.0, 0.012, 0.006)
    assert base["jet misalignment"] == pytest.approx(0.0) and base["jet miss/slip"] == 0.0
    off = L.jet_losses(100.0, 0.03, 466.0, 0.5, 15.0, 293.0, 0.012, 0.006, lateral_offset=0.6e-3,
                       miss_fraction=0.05)
    P0 = L.bucket_work(0.03, 466.0, 100.0, 0.5, 15.0)
    assert off["jet misalignment"] == pytest.approx(0.02 * P0)
    assert off["jet miss/slip"] == pytest.approx(0.05 * P0)


def test_oil_viscosity_grades():
    for g, (n40, n100) in L.OIL_GRADES.items():
        assert L.oil_viscosity(g, 40.0)[1] == pytest.approx(n40, rel=1e-6)
        assert L.oil_viscosity(g, 100.0)[1] == pytest.approx(n100, rel=1e-6)
        assert L.oil_viscosity(g, 20.0)[1] > n40


def test_petroff_and_raimondi_boyd_agree_when_lightly_loaded():
    mu, R, Lb, cr, w = 0.02, 4e-3, 14e-3, 8e-6, W_START
    tp = L.petroff_torque(mu, R, Lb, cr, w)
    S = L.sommerfeld(mu, R, Lb, cr, w, 1.0)
    assert S > 10
    t_rb = (cr / R) * L.rb_friction_variable(S) * 1.0 * R
    assert t_rb == pytest.approx(tp, rel=0.02)
    # Heavily loaded: friction exceeds Petroff
    S2 = L.sommerfeld(mu, R, Lb, cr, w, 3000.0)
    assert (cr / R) * L.rb_friction_variable(S2) * 3000.0 * R > tp
    # table continuity at its end
    assert L.rb_friction_variable(1.33 * 0.999) == pytest.approx(L.rb_friction_variable(1.33 * 1.001), rel=5e-3)


def test_bearing_magnitudes():
    b = L.bearing_torque(W_START, L.BearingSpec(oil="VG22", oil_T_C=40.0))
    assert 10 < b["torque"] * W_START < 60       # tens of watts for two bushings
    ball = L.bearing_torque(W_START, L.BearingSpec(kind="ball"))
    assert 2 < ball["torque"] * W_START < 30
    assert L.thrust_washer_torque(5.0, 0.1, 6e-3) == pytest.approx(3e-3)


def test_belt_speed_checks():
    w = gas.rpm_to_rad_s(10000)
    assert L.belt_speed(w, 0.024) == pytest.approx(12.57, rel=1e-3)
    big = L.belt_loss(w, L.BeltSpec(wheel_pulley_d=0.1), 1000.0)
    assert big["over_speed"]
    ok = L.belt_loss(w, L.BeltSpec(), 1000.0)
    assert not ok["over_speed"] and ok["pulley_ok"]
    assert ok["power"] == pytest.approx(30.0, abs=2.0)
    assert ok["windage"] < 1.0


def test_vent_area():
    A = L.exhaust_vent_area(0.03, T=250.0, v_target=15.0, entrained_multiplier=1.0)
    assert A == pytest.approx(0.03 / (gas.density(gas.P_ATM, 250.0) * 15.0))


def test_total_torque_consistent_with_breakdown():
    m = L.LossModel()
    tq = L.total_loss_torque(W_START, m, 0.03, 466.0, load_torque=1.0)
    P = sum(L.loss_breakdown(W_START, m, 0.03, 466.0, load_torque=1.0).values())
    assert tq * W_START == pytest.approx(P)
    assert L.total_loss_torque(0.0, m) >= 0.0


def test_budget_closes_and_baseline_sane():
    from hackallax.config import load_config
    cfg = load_config()
    budgets = L.baseline_budgets(cfg)
    for _, b in budgets:
        total = b["P_net"] + sum(b["losses"].values())
        assert total == pytest.approx(b["P_jet"], rel=1e-9)
        assert 0 < b["P_net"] < b["P_jet"]
    start = budgets[0][1]
    assert start["P_jet"] == pytest.approx(3257, rel=0.01)
    assert start["U_over_c"] == pytest.approx(0.216, abs=0.005)
    # bucket windage is the largest parasitic at start
    par = {k: start["losses"][k] for k in L.SHAFT_KEYS}
    assert max(par, key=par.get) == "bucket windage"


def test_mitigations_ranked_and_positive_for_shroud():
    rows = L.rank_mitigations()
    gains = [r[1] for r in rows]
    assert gains == sorted(gains, reverse=True)
    d = {r[0]: r[1] for r in rows}
    assert d["stationary shroud around bucket path"] > 0
    assert d["sand / smooth bucket surfaces"] > 0
