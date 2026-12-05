import dataclasses

import pytest

from hackallax.config import load_config
from hackallax.simulate import simulate


@pytest.fixture(scope="module")
def notes_cfg():
    base = load_config()
    return dataclasses.replace(
        base, supply=dataclasses.replace(base.supply, restriction_d=4.0e-3, restriction_cd=0.8))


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
