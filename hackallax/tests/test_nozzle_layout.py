import dataclasses
import math

import pytest

from hackallax import gas
from hackallax import nozzle_layout as nl
from hackallax.config import load_config


@pytest.fixture(scope="module")
def design():
    return nl.design_nozzle(load_config())


def test_internal_lengths_match_angles(design):
    lay, _ = design
    assert math.tan(math.radians(lay.converge_half_angle_deg)) * lay.converge_len == pytest.approx(
        0.5 * (lay.inlet_bore - lay.throat_d))
    assert math.tan(math.radians(lay.diverge_half_angle_deg)) * lay.diverge_len == pytest.approx(
        0.5 * (lay.exit_d - lay.throat_d))
    assert math.tan(math.radians(lay.taper_half_angle_deg)) * lay.taper_len == pytest.approx(
        0.5 * (lay.body_d - lay.tip_od))
    assert lay.tip_od == pytest.approx(lay.exit_d + 2 * lay.tip_wall)
    assert lay.overall_len == pytest.approx(lay.port_start + lay.port_depth)


def test_profile_is_monotonic_and_port_in_full_body(design):
    lay, _ = design
    inner, outer = lay.profile()
    us = [u for u, _ in inner]
    assert us == sorted(us)
    assert inner[0] == (0.0, pytest.approx(lay.exit_d / 2))
    assert inner[-1][0] == pytest.approx(lay.overall_len)
    # the threaded port sits in the full 22 mm body, not in the taper
    assert lay.port_start >= lay.taper_len - 1e-12
    # wall everywhere positive
    for u, r in inner:
        assert float(lay.outer_radius(u)) > r


def test_contact_point_baseline(design):
    lay, _ = design
    assert lay.pitch_r == pytest.approx(0.100)
    assert lay.tip_r == pytest.approx(0.10875)
    assert lay.contact_y == pytest.approx(-math.sqrt(lay.tip_r ** 2 - lay.pitch_r ** 2))
    assert lay.contact_y == pytest.approx(-42.7e-3, abs=0.05e-3)
    assert lay.jet_path_to_square == pytest.approx(lay.standoff - lay.contact_y)
    assert lay.jet_path_to_square == pytest.approx(54.7e-3, abs=0.1e-3)


def test_min_standoff(design):
    lay, _ = design
    ms = nl.min_standoff(lay)
    # 10.4 mm with the 4.0 mm throat, 10.9 mm with the 5.0 mm throat's bigger tip
    assert 9.5e-3 < ms < 12e-3
    thick = dataclasses.replace(lay, tip_wall=lay.tip_wall + 0.5e-3)    # bigger tip OD
    assert nl.min_standoff(thick) > ms
    at_min = dataclasses.replace(lay, standoff=ms)
    assert at_min.min_clearance == pytest.approx(lay.gap, abs=0.02e-3)


def test_clearance_at_design_standoff(design):
    lay, _ = design
    assert lay.standoff == pytest.approx(12e-3)
    assert lay.min_clearance >= lay.gap
    # the closest point is the exit lip: room under the jet line minus the tip radius
    assert lay.min_clearance == pytest.approx(float(lay.room(0.0)) - lay.tip_od / 2, abs=0.05e-3)


def test_body_stress_lame():
    p, a, b = 1.0e6, 5e-3, 11e-3
    s = nl.body_stress(p, 2 * a, 2 * b)
    assert s["hoop"] == pytest.approx(p * (a * a + b * b) / (b * b - a * a))
    assert s["radial"] == pytest.approx(-p)
    assert s["axial"] == pytest.approx(p * a * a / (b * b - a * a))
    # thin-wall limit: hoop -> p r / t
    thin = nl.body_stress(p, 100e-3, 101e-3)
    assert thin["hoop"] == pytest.approx(p * 50.25e-3 / 0.5e-3, rel=0.01)


def test_mean_inlet_pressure_sane():
    cfg = load_config()
    p_mean, T_mean, p_start, p_end = nl.inlet_pressures(cfg)
    assert gas.pa_to_psig(p_end) < gas.pa_to_psig(p_mean) < gas.pa_to_psig(p_start)
    if cfg.supply.regulator_p is not None:
        assert p_start < cfg.supply.regulator_p
    assert 200 < T_mean < 300


def test_build_step(tmp_path, design):
    pytest.importorskip("cadquery")
    lay, _ = design
    path, solid = nl.build_step(lay, tmp_path / "nozzle.step")
    assert solid.isValid() and len(solid.Solids()) == 1
    bb = solid.BoundingBox()
    assert bb.xlen == pytest.approx(lay.overall_len * 1e3, abs=1e-3)
    assert bb.ylen == pytest.approx(lay.body_d * 1e3, abs=1e-3)
    assert (tmp_path / "nozzle.step").stat().st_size > 1000


def test_drawing_main(tmp_path):
    pytest.importorskip("cadquery")
    from hackallax.cadgen import nozzle_drawing

    files = nozzle_drawing.main(tmp_path)
    assert files["step"].exists() and files["drawing"].exists()
    assert files["drawing"].stat().st_size > 50_000
