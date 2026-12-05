import math

import pytest

from hackallax import geometry as g
from hackallax.config import load_config


def test_notes_pelton_numbers():
    # notes: D = 200 mm, d = 6 mm -> m ~33, z ~30 (Tygun), pitch ~21 mm
    p = g.design_pelton(0.200, 0.006)
    assert p.jet_ratio == pytest.approx(33.3, abs=0.1)
    assert p.z_tygun == pytest.approx(31.7, abs=0.1)
    assert p.z_tygun == pytest.approx(30, abs=2)
    assert p.z == 32
    p30 = g.design_pelton(0.200, 0.006, z=30)
    assert p30.pitch == pytest.approx(0.021, abs=0.0005)
    assert p.bucket_width.min == pytest.approx(0.024) and p.bucket_width.max == pytest.approx(0.030)
    assert p.bucket_length.nom == pytest.approx(0.015)
    assert p.bucket_depth.min == pytest.approx(0.0048) and p.bucket_depth.max == pytest.approx(0.0072)
    assert p.notch_width.nom == pytest.approx(0.0069)
    assert p.splitter_deflection_deg == 165.0
    assert p.outer_d == pytest.approx(0.215)


def test_interception_criterion():
    r, R, d = 0.1, 0.1075, 0.006
    # monotonic: more buckets needed at higher U/c
    zs = [g.min_bucket_count(r, R, d, x) for x in (0.1, 0.3, 0.5, 0.7)]
    assert zs == sorted(zs) and zs[0] < zs[-1]
    # outer streamline is critical
    assert g.max_bucket_pitch_angle(r, R, d, 0.5) < g.max_bucket_pitch_angle(r, R, d, 0.5, y=0.0)
    # at U/c = 0 the limit is the full geometric chord angle 2 phi
    phi = math.acos((r + d / 2) / R)
    assert g.max_bucket_pitch_angle(r, R, d, 0.0) == pytest.approx(2 * phi)
    # capture is 1 when the count satisfies the criterion, below 1 otherwise
    z = g.min_bucket_count(r, R, d, 0.5)
    assert g.pelton_jet_capture(0.5, z, r, R, d) == pytest.approx(1.0)
    assert g.pelton_jet_capture(0.5, z // 2, r, R, d) < 1.0
    assert g.pelton_jet_capture([0.2, 0.9], z, r, R, d)[1] < 1.0


def test_capture_hooks_into_wheel():
    from hackallax import wheel
    cfg = load_config()
    p = g.design_from_config(cfg)
    assert isinstance(p, g.PeltonGeometry)
    e1 = wheel.wheel_efficiency(0.8, cfg.wheel)
    e2 = wheel.wheel_efficiency(0.8, cfg.wheel, capture=p.jet_capture)
    assert e2 < e1


def test_turgo_sizing():
    t = g.design_turgo(0.200, 0.006)
    assert 20 <= t.z <= 24
    assert t.hub_r < 0.1 - 0.003 and t.shroud_r > 0.1 + 0.003
    assert t.blade_inlet_deg == pytest.approx(23.4, abs=0.1)
    # Zweifel: Z recovered from the chosen chord
    a1, a2 = math.radians(90 - t.blade_inlet_deg), math.radians(90 - t.blade_exit_deg)
    Z = 2 * (t.pitch / t.axial_chord) * math.cos(a2) ** 2 * (math.tan(a1) + math.tan(a2))
    assert Z == pytest.approx(0.8)
    assert t.outer_d > 2 * t.shroud_r


def test_nozzle_placement_and_splitter():
    p = g.design_pelton(0.200, 0.006)
    n = g.nozzle_placement(p, standoff=0.012)
    assert n.jet_centerline_r == pytest.approx(0.1)
    assert n.nozzle_tip_xyz[1] == pytest.approx(0.1)
    # standoff to the tip circle along the inner jet edge
    x_entry = -math.sqrt(p.tip_radius**2 - (0.1 - 0.003) ** 2)
    assert n.nozzle_tip_xyz[0] == pytest.approx(x_entry - 0.012)
    assert n.allowed_offset == pytest.approx(0.0006)
    assert n.adjust_range >= n.tolerance_worst
    s0 = g.splitter_offset_effect(0.0, 0.006)
    assert s0.split_major == pytest.approx(0.5) and s0.efficiency_factor == 1.0
    s = g.splitter_offset_effect(0.003, 0.006, mdot=0.03, w_rel=366)
    assert s.split_major == pytest.approx(1.0)
    assert s.side_force == pytest.approx(0.03 * 0.5 * 366 * math.sin(math.radians(15)))
    t = g.nozzle_placement(g.design_turgo(0.2, 0.006))
    assert t.nozzle_tip_xyz[2] < 0


def test_envelope():
    e200 = g.wheel_envelope(g.design_pelton(0.200, 0.006))
    e250 = g.wheel_envelope(g.design_pelton(0.250, 0.006))
    assert e200.fits_bed(0.256, 0.256)
    assert not e250.fits_bed(0.256, 0.256)
    assert e250.fits_bed(0.350, 0.320)


def test_exhaust_and_multi_nozzle():
    p = g.design_pelton(0.200, 0.006)
    lo = g.exhaust_check(100.0, 466.0, p)
    hi = g.exhaust_check(233.0, 466.0, p)
    assert lo.c_u2 < 0 < hi.c_u2
    assert not lo.interferes_with_nozzles and not hi.interferes_with_nozzles
    assert lo.next_blade_clearance == pytest.approx(p.pitch * math.tan(math.radians(15)))
    # a nozzle placed right where the forward exhaust travels must be flagged
    bad = g.exhaust_check(233.0, 466.0, p, nozzle_azimuths_deg=(0.0, 60.0), nozzle_body_d=0.08)
    assert 1 in bad.interferes_with_nozzles
    m = g.multi_nozzle_check(p, 2, [100.0, 233.0], 466.0)
    assert m.ok and m.spacing_deg == 180.0
    m10 = g.multi_nozzle_check(p, 10, [100.0], 466.0)
    assert not m10.ok


def test_export(tmp_path):
    p = g.design_pelton(0.200, 0.006)
    params = g.export_parameters(p, g.nozzle_placement(p))
    assert params["blade_count"] == 32 and params["pitch_d_mm"] == 200.0
    path = g.write_parameters_csv(tmp_path / "pelton.csv", params)
    text = path.read_text().splitlines()
    assert text[0] == "name,value,unit"
    assert "pitch_d_mm,200.0,mm" in text
    tp = g.export_parameters(g.design_turgo(0.2, 0.006))
    assert "hub_r_mm" in tp and tp["type"] == "turgo"
