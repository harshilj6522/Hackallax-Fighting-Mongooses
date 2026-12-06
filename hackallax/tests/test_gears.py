import numpy as np
import pytest

from hackallax import gears
from hackallax.gears import GearPair, HUB_MIN_PINION_ROOT_MM

P, RPM = 822.0, 8700.0


def test_ratio_is_step_down():
    g = GearPair(16, 80)
    assert g.ratio == pytest.approx(5.0)


def test_geometry_5_to_1():
    g = GearPair(16, 80)
    assert g.center_distance_mm == pytest.approx(96.0)
    assert g.outside_dia_mm(80) == pytest.approx(164.0)
    assert g.root_dia_mm(16) >= HUB_MIN_PINION_ROOT_MM


def test_geometry_5_to_3():
    g = GearPair(18, 30)
    assert g.center_distance_mm == pytest.approx(48.0)
    assert g.root_dia_mm(18) >= HUB_MIN_PINION_ROOT_MM


def test_lewis_margins_match_docs():
    pairs = gears.candidate_pairs()
    assert pairs["6:1 baseline"].bending_margin(P, RPM) == pytest.approx(1.23, abs=0.01)
    assert pairs["5:1 fallback"].bending_margin(P, RPM) == pytest.approx(1.30, abs=0.01)
    assert pairs["5:3 compact"].bending_margin(P, RPM) == pytest.approx(0.78, abs=0.01)
    assert GearPair(18, 30, plates_pinion=2, plates_gear=2).bending_margin(P, RPM) == pytest.approx(0.18, abs=0.01)


def test_mesh_loss_values():
    assert GearPair(16, 80).mesh_loss_fraction() == pytest.approx(0.034, abs=0.001)
    assert GearPair(18, 30).mesh_loss_fraction() == pytest.approx(0.038, abs=0.001)


def test_mesh_loss_scales_with_friction():
    a = GearPair(18, 30, friction=0.1).mesh_loss_fraction()
    b = GearPair(18, 30, friction=0.2).mesh_loss_fraction()
    assert b == pytest.approx(2 * a)


def test_baseline_is_hunting_tooth():
    import math
    g = gears.candidate_pairs()["6:1 baseline"]
    assert math.gcd(g.z_pinion, g.z_gear) == 1
    assert g.center_distance_mm == pytest.approx(113.0)


def test_contact_stress_above_yield():
    for g in gears.candidate_pairs().values():
        s = g.contact_stress(P, RPM)
        assert 250e6 < s < 420e6
        if g.ratio > 3:  # the 6:1 and 5:1 pairs; 30/50 sits just under yield
            assert s > g.material.yield_strength


def test_bearing_load_range():
    for g in gears.candidate_pairs().values():
        assert 30 <= g.bearing_load(P, RPM) <= 61


def test_contact_ratio_above_1_4():
    for g in gears.candidate_pairs().values():
        assert g.contact_ratio() > 1.4


def test_loss_torque_form():
    g = GearPair(16, 80)
    f = g.mesh_loss_fraction()
    t_out = 1.0
    t_loss = g.loss_torque_at_wheel(t_out)
    assert t_out / (t_out + t_loss) == pytest.approx(1 - f)


def test_from_toml():
    g = gears.from_toml({"z_pinion": 18, "z_gear": 30, "plates_pinion": 2,
                         "plates_gear": 2})
    assert g.face_mm == pytest.approx(6.35)


def test_too_few_teeth():
    with pytest.raises(ValueError):
        gears.lewis_y(10)
