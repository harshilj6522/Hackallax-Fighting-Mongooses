import pytest

from hackallax import electronics as el
from hackallax.config import load_config


def test_group_series_parallel_values():
    g = el.Group(10.0, 2, 2)          # 2 series x 2 parallel of 10 ohm
    assert g.count == 4
    assert g.resistance == pytest.approx(10.0)
    assert g.power_per_resistor(5.0) == pytest.approx(2.5 ** 2 * 10.0)


def test_wiring_adds_groups_in_series():
    w = el.Wiring((el.Group(10.0, 3, 1), el.Group(1.0, 1, 2)))
    assert w.resistance == pytest.approx(30.5)
    assert not w.single_path
    assert el.Wiring((el.Group(10.0, 3, 1),)).single_path


def test_enumeration_respects_bank_counts():
    bank = {1.0: 6, 10.0: 4}
    ws = el.enumerate_wirings(bank)
    for w in ws:
        used = {}
        for g in w.groups:
            used[g.r0] = used.get(g.r0, 0) + g.count
        assert all(used[r] <= bank[r] for r in used)
    rs = {round(w.resistance, 3) for w in ws}
    assert 46.0 in rs and 30.0 in rs          # all in series; 3 x 10 ohm
    assert max(rs) == pytest.approx(46.0)
    assert not any(27.0 <= r < 30.0 for r in rs)   # no values between 26 and 30 ohm with this bank


def test_parse_bank():
    assert el.parse_bank("1:6,10:4") == {1.0: 6, 10.0: 4}


def test_run_obeys_ohms_law():
    cfg = el.with_ratio(load_config(), 4.0)
    motor = el.MOTORS[-1]
    r = el.run(cfg, motor, 30.0)
    i = r.current.max()
    assert r.load_voltage.max() == pytest.approx(i * 30.0, rel=1e-6)
    assert r.average_power > 0


def test_open_load_runs_away():
    cfg = el.with_ratio(load_config(), 4.0)
    motor = el.MOTORS[-1]
    closed = el.run(cfg, motor, 30.0)
    opened = el.run(cfg, motor, 30.0, open_at=5.0)
    assert opened.wheel_rpm.max() > 1.5 * closed.wheel_rpm.max()


def test_dynamic_brake_time_constant():
    m = el.MOTORS[-1]
    d10 = el.dynamic_brake(m, 6.0, 8000.0, 10.0, j_wheel=1.6e-3)
    d20 = el.dynamic_brake(m, 6.0, 8000.0, 20.0, j_wheel=1.6e-3)
    # tau = J / b with b proportional to 1 / (Rw + RL)
    assert d20["tau_s"] / d10["tau_s"] == pytest.approx((m.r_winding + 20) / (m.r_winding + 10), rel=1e-9)
    assert not d10["over_current"]
    assert el.dynamic_brake(m, 6.0, 8000.0, 1.0, j_wheel=1.6e-3)["over_current"]


def test_to_dc_machine_matches_motor():
    m = el.MOTORS[-1]
    dc = el.to_dc_machine(m)
    op = dc.operating_point(6000.0, 6.0, 10.0)
    assert op["gen_rpm"] == pytest.approx(1000.0)
    assert op["emf_V"] == pytest.approx(m.ke_v_per_rpm * 1000.0, rel=1e-6)
