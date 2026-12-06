import math

import pytest

cq = pytest.importorskip("cadquery")

from hackallax import bucket_mount as bmt  # noqa: E402
from hackallax.cadgen import pelton_bucket as pb  # noqa: E402


def test_jet_force_and_cycles():
    jet = bmt.Jet()
    assert jet.force() == pytest.approx(17.1, abs=0.2)
    assert bmt.cycles(8700, 30, 20) == pytest.approx(87_000)


def test_bucket_mass_from_cad():
    m = bmt.MountDesign()
    bm = bmt.bucket_mass(m)
    cup = pb.mass_g(pb.build_bucket(root=False), 1010.0)
    # cup part above the tab top is close to the bare cup, the tab adds the rest
    assert bm.mass(1010.0, "cup") * 1e3 == pytest.approx(cup, rel=0.25)
    assert 2.5 < bm.mass(1010.0) * 1e3 < 4.0
    assert 80 < bm.cg_total[0] < 95
    # bolt group sits on the tangential centre of mass
    assert bmt.resolved(m).y_g == pytest.approx(bm.cg_total[1], abs=0.05)


def test_centrifugal_load_matches_m_r_w2():
    r = bmt.check(bmt.MountDesign(), "hp_mjf_pa12", 8700)
    bm = bmt.bucket_mass(bmt.MountDesign())
    w = 8700 * 2 * math.pi / 60
    assert r.F_c == pytest.approx(bm.mass(1010.0) * bm.cg_total[0] * 1e-3 * w * w, rel=1e-6)


def test_sandwich_has_no_prying_lap_does():
    s = bmt.check(bmt.MountDesign(layout="sandwich"), "bambu_pa6_cf")
    a = bmt.check(bmt.MountDesign(layout="radial"), "bambu_pa6_cf")
    assert s.bolt_tension_N == 0.0
    assert a.bolt_tension_N > 10.0
    sep_s, _ = bmt.separation_rpm(bmt.MountDesign(layout="sandwich"), "bambu_pa6_cf")
    sep_a, _ = bmt.separation_rpm(bmt.MountDesign(layout="radial"), "bambu_pa6_cf")
    assert sep_s > 1.5 * sep_a


def test_pla_ok_at_target_not_at_runaway():
    m = bmt.MountDesign()
    r = bmt.check(m, "bambu_pla_basic", bmt.RPM_DESIGN, sleeve=True)
    assert r.worst.sf > 1.5
    sep, _ = bmt.separation_rpm(m, "bambu_pla_basic")
    assert bmt.RPM_DESIGN * 1.5 < sep < bmt.RPM_RUNAWAY_LOW
    sep_cf, _ = bmt.separation_rpm(m, "bambu_pa6_cf")
    assert sep_cf > bmt.RPM_RUNAWAY_LOW


def test_lame_disc_matches_structures():
    from hackallax import structures as st
    a, b, w = 0.015, 0.089, 1000.0
    _, s_bore = bmt.lame_rotating_annulus(a, a, b, 2700, 0.33, w)
    assert s_bore == pytest.approx(st.bored_disc_hoop_stress(2700, 0.33, w, a, b), rel=1e-9)
    sr, _ = bmt.lame_rotating_annulus(b, a, b, 2700, 0.33, w, p_out=1e6)
    assert sr == pytest.approx(1e6, rel=1e-9)


def test_disc_ok_at_runaway_both_alloys():
    for alloy in bmt.DISC_MATERIALS:
        d = bmt.check_disc(bmt.MountDesign(), "bambu_pa6_cf", alloy, bmt.RPM_RUNAWAY_LOW)
        assert d.sf_hole > 1.5


def test_sorting_reduces_imbalance():
    masses = [3.30 + 0.01 * (i % 7) for i in range(24)]
    assert bmt.sorted_pair_imbalance(masses) < bmt.random_imbalance(masses)


def test_cad_outputs(tmp_path):
    from hackallax.cadgen import bucket_mount as cbm
    step = cbm.export_step(path=tmp_path / "b.step")
    dxf = cbm.export_dxf(path=tmp_path / "p.dxf")
    assert step.stat().st_size > 1000
    assert dxf.read_text().count("CIRCLE") >= 2 + 48
