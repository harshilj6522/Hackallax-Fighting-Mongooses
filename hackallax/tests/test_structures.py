import math

import pytest

from hackallax import structures as st
from hackallax.config import load_config


def test_notes_pa12_disc_and_rim():
    # Design notes: PA12 rho 1010, U = 100 m/s -> disc center ~4.3 MPa, thin rim ~10 MPa.
    assert st.solid_disc_center_stress(1010, 0.4, 100.0) == pytest.approx(4.3e6, rel=0.01)
    assert st.thin_rim_stress(1010, 100.0) == pytest.approx(10.1e6, rel=1e-6)


def test_notes_bucket_pull():
    # 2 g bucket at 100 mm and 10,000 rpm -> ~220 N.
    F = st.centrifugal_force(0.002, 0.100, st.rpm_to_omega(10_000))
    assert F == pytest.approx(219.3, rel=0.01)


def test_notes_cycles():
    assert st.jet_cycles(10_000, 30.0) == pytest.approx(5000)


def test_small_bore_doubles_center_stress():
    rho, nu, w, b = 1000.0, 0.35, 1000.0, 0.1
    solid = st.solid_disc_center_stress(rho, nu, w * b)
    bored = st.bored_disc_hoop_stress(rho, nu, w, 1e-6, b)
    assert bored == pytest.approx(2 * solid, rel=1e-6)


def test_max_rim_speed_roundtrip():
    U = st.max_rim_speed(20e6, 1000.0, "solid", nu=0.4)
    assert st.solid_disc_center_stress(1000.0, 0.4, U) == pytest.approx(20e6)
    assert st.max_rim_speed(10e6, 1000.0) == pytest.approx(100.0)
    assert st.rpm_for_rim_speed(100.0, 0.2) == pytest.approx(9549.3, rel=1e-4)


def test_ring_with_buckets():
    rho, A, R, w = 1000.0, 1e-4, 0.1, 1000.0
    bare = st.ring_hoop_stress(rho, A, R, w)
    assert bare == pytest.approx(rho * (w * R) ** 2)
    loaded = st.ring_hoop_stress(rho, A, R, w, 30, 0.002)
    extra = 30 * 0.002 * R * w ** 2 / (2 * math.pi * A)
    assert loaded == pytest.approx(bare + extra)
    rho_eff = st.ring_effective_density(rho, A, R, 30, 0.002)
    assert rho_eff * (w * R) ** 2 == pytest.approx(loaded)


def test_edge_load_solid_disc_uniform():
    assert st.edge_load_hoop_at_bore(1e6, 0.0, 0.1) == 1e6
    assert st.edge_load_hoop_at_bore(1e6, 1e-6, 0.1) == pytest.approx(2e6, rel=1e-6)


def test_jet_force_and_root():
    F = st.jet_force_on_bucket(0.030, 466.0, 0.0, 0.5, 15.0)
    assert F == pytest.approx(0.030 * 466 * (1 + 0.5 * math.cos(math.radians(15))))
    assert st.jet_force_on_bucket(0.03, 466.0, U=500.0) == 0.0
    s_t, s_b = st.bucket_root_stress(200.0, 20.0, 0.01, 0.02, 0.005)
    assert s_t == pytest.approx(2e6)
    assert s_b == pytest.approx(6 * 20 * 0.01 / (0.02 * 0.005 ** 2))


def test_inertia_and_generator_reflection():
    d = st.RotorDesign(generator_inertia=0.016, belt_ratio=4.0)
    mp = st.mass_properties(d, "bambu_paht_cf")
    assert mp.J_generator_reflected == pytest.approx(0.001)
    assert mp.J_buckets == pytest.approx(30 * 0.002 * 0.1 ** 2)
    assert mp.J_total > mp.J_wheel > 0
    assert 0.1 < mp.wheel_mass < 1.0
    assert st.kinetic_energy(2.0, 3.0) == 9.0


def test_iso1940():
    w = st.rpm_to_omega(10_000)
    r = st.iso1940_residual_unbalance(6.3, 0.3, w, 0.1)
    assert r["e_per_um"] == pytest.approx(6.3 / w * 1e3)
    assert r["mass_at_r_g"] == pytest.approx(r["U_per_gmm"] / 100.0)
    assert r["force_N"] == pytest.approx(st.imbalance_force(r["mass_at_r_g"] * 1e-3, 0.1, w))


def test_bed_fit():
    assert st.bed_fit(0.200, "bambu_x1c").fits
    assert not st.bed_fit(0.200, "bambu_x1c").warn
    w = st.bed_fit(0.240, "bambu_x1c")
    assert w.fits and w.warn
    assert not st.bed_fit(0.200, "bambu_a1_mini").fits
    assert st.bed_fit(0.300, "bambu_h2d").fits


def test_hub_joint():
    F, tau, bear = st.bolt_loads(2.0, 4, 0.02, 0.004, 0.006)
    assert F == pytest.approx(25.0)
    assert bear == pytest.approx(25.0 / (0.004 * 0.006))
    assert st.bore_growth(10e6, 0.015, 3e9) == pytest.approx(5e-5)
    # Aluminum hub barely grows compared with a nylon bore.
    assert st.solid_shaft_growth(2700, 0.33, 69e9, st.rpm_to_omega(10_000), 0.015) < 1e-6


def test_containment_scales_with_energy():
    d = st.RotorDesign()
    a = st.containment_estimate(1000.0, d)
    b = st.containment_estimate(4000.0, d)
    for k in st.CONTAINMENT_MATERIALS:
        assert b[k]["recommended_m"] > a[k]["recommended_m"] > 0
    assert a["pc_sheet"]["recommended_m"] > a["steel_1018"]["recommended_m"]


def test_check_rotor_report():
    d = st.RotorDesign.from_config(load_config())
    rep = st.check_rotor(d, "bambu_paht_cf", 10_000)
    names = [c.name for c in rep.checks]
    assert any("ring" in n for n in names)
    assert any("bed fit" in n for n in names)
    assert all(c.status in ("pass", "warn", "fail", "info") for c in rep.checks)
    # Runaway at 0.8 c bursts any printed wheel.
    runaway = next(c for c in rep.checks if c.name.startswith("runaway"))
    assert runaway.status == "fail"
    assert rep.worst == "fail"
    text = rep.summary()
    assert "Overall" in text and "bambu_paht_cf" in text
    # Low speed passes the stress checks.
    slow = st.check_rotor(d, "bambu_paht_cf", 3_000, runaway_rim_speed=40.0)
    assert slow.worst == "pass"


def test_stress_scales_with_rim_speed_not_size():
    # Same rim speed on two diameters gives the same ring stress (bare ring).
    s1 = st.ring_hoop_stress(1060, 1e-4, 0.10, 100.0 / 0.10)
    s2 = st.ring_hoop_stress(1060, 1e-4, 0.125, 100.0 / 0.125)
    assert s1 == pytest.approx(s2)
    rep_small = st.check_rotor(st.RotorDesign(), "hp_mjf_pa12", 9_549.3, printer=None)
    assert rep_small.rim_speed == pytest.approx(100.0, rel=1e-4)
