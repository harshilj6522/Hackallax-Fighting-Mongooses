import numpy as np
import pytest

from hackallax import generator as gen
from hackallax.generator import EXAMPLES, RPM

B = gen.target_b()


def test_target_b():
    assert B == pytest.approx(9.9e-4, rel=0.01)


def test_b_formula_round_trip():
    m = EXAMPLES["treadmill"]
    rl = m.load_for_b(1.7, B)
    assert m.viscous_b(1.7, rl) == pytest.approx(B)


def test_treadmill_at_5_to_3():
    m = EXAMPLES["treadmill"]
    rl = m.load_for_b(5 / 3, B)
    op = m.operating_point(8700, 5 / 3, rl)
    assert rl == pytest.approx(20.9, abs=0.05)
    assert op["gen_rpm"] == pytest.approx(5220, abs=20)
    assert op["emf_V"] == pytest.approx(135, abs=1)
    assert op["current_A"] == pytest.approx(6.07, abs=0.05)
    assert op["efficiency"] == pytest.approx(0.933, abs=0.002)
    assert op["p_shaft_W"] == pytest.approx(822, rel=1e-3)


def test_treadmill_at_5_to_1_wastes_power():
    m = EXAMPLES["treadmill"]
    rl = m.load_for_b(5.0, B)
    op = m.operating_point(8700, 5.0, rl)
    assert rl == pytest.approx(1.0, abs=0.05)
    assert op["efficiency"] < 0.45


def test_treadmill_window():
    lo, hi = EXAMPLES["treadmill"].ratio_window(B, 8700)
    assert lo == pytest.approx(1.3, abs=0.02)
    assert hi == pytest.approx(2.0, abs=0.05)


def test_low_voltage_motors_have_no_window():
    assert EXAMPLES["scooter_24v"].ratio_window(B, 8700) is None
    assert EXAMPLES["hobby_12v"].ratio_window(B, 8700) is None


def test_5_to_1_needs_high_ke():
    # with 20 ohm load and ~1 ohm winding, 5:1 needs about 75 V/krpm
    m = gen.placeholder_from_b(5.0, 20.0, 1.0)
    assert m.ke_v_per_krpm == pytest.approx(75, abs=3)


def test_load_fns_energy_balance():
    m = EXAMPLES["treadmill"]
    f = 0.038
    tq, pw = gen.make_load_fns(m, 5 / 3, 20.8, mesh_loss_fraction=f)
    w = 8700 * RPM
    p_wheel = tq(w) * w
    eff = 20.8 / (20.8 + m.rw_ohm)
    assert pw(w) == pytest.approx(p_wheel * (1 - f) * eff, rel=1e-9)


def test_load_fns_vectorised():
    tq, pw = gen.make_load_fns(EXAMPLES["treadmill"], 1.7, 20.0)
    w = np.linspace(0, 1000, 5)
    assert tq(w).shape == (5,)
    assert tq(0.0) == 0.0


def test_from_toml_unverified():
    m = gen.from_toml({"ke_v_per_krpm": 26, "rw_ohm": 1.5, "max_rpm": 6700,
                       "max_voltage": 180, "max_current": 15})
    assert m.verified is False
