import dataclasses

import pytest

from hackallax.config import notes_config
from hackallax.simulate import simulate


@pytest.fixture(scope="module")
def notes_cfg():
    return notes_config()


def test_lossless_run_close_to_notes(notes_cfg):
    # The design notes' quasi-steady model had no losses or spin-up: ~585 W avg, ~1.36 kW peak.
    res = simulate(notes_cfg, dt=4e-3, include_losses=False)
    assert res.average_power == pytest.approx(585, rel=0.15)
    assert res.peak_1s[0] == pytest.approx(1360, rel=0.15)


def test_losses_reduce_power_and_spinup(notes_cfg):
    a = simulate(notes_cfg, dt=4e-3, include_losses=False)
    b = simulate(notes_cfg, dt=4e-3)
    assert b.average_power < a.average_power
    assert b.wheel_rpm.max() < a.wheel_rpm.max()
    assert b.omega[0] == 0.0 and b.time_to_90pct_peak_speed > 0.1


def _drive(cfg, kind, z_gear=80, friction=None):
    from hackallax.config import DriveConfig, GearsConfig
    g = GearsConfig(z_pinion=16, z_gear=z_gear,
                    friction=GearsConfig.friction if friction is None else friction)
    return dataclasses.replace(cfg, drive=DriveConfig(kind), gears=g,
                               wheel=dataclasses.replace(cfg.wheel, belt_ratio=g.ratio))


def test_baseline_uses_gear_ratio():
    from hackallax.config import load_config
    cfg = load_config()
    assert cfg.drive.type == "gears"
    assert cfg.wheel.belt_ratio == pytest.approx(cfg.gears.z_gear / cfg.gears.z_pinion)


def test_gear_mesh_loss_replaces_belt():
    from hackallax.config import load_config
    from hackallax import losses
    cfg = _drive(load_config(), "gears")
    m = losses.LossModel.from_config(cfg)
    b = losses.loss_breakdown(800.0, m, 0.02, 400.0, load_torque=0.9)
    assert b["belt"] == 0.0 and b["gear mesh"] > 0.0
    assert b["gear mesh"] == pytest.approx(0.9 * 800 * m.gear_loss_fraction / (1 - m.gear_loss_fraction))


def test_belt_and_gears_close_at_same_ratio():
    from hackallax.config import load_config
    cfg = dataclasses.replace(load_config(), generator=dataclasses.replace(load_config().generator, r_load=20.0))
    belt = simulate(_drive(cfg, "belt"), dt=5e-3)
    gear = simulate(_drive(cfg, "gears"), dt=5e-3)
    # belt reproduces the earlier 495 W average; the 3.4 % mesh loss is about the belt loss
    assert belt.average_power == pytest.approx(495, rel=0.02)
    assert gear.average_power == pytest.approx(belt.average_power, rel=0.03)
    frictionless = simulate(_drive(cfg, "gears", friction=0.0), dt=5e-3)
    assert frictionless.average_power > gear.average_power
