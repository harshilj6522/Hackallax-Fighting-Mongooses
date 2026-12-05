import pytest

from hackallax import gas
from hackallax.config import load_config


def test_choked_constant():
    assert gas.choked_flux_constant() == pytest.approx(0.0404, abs=2e-4)


def test_tank_from_notes():
    cfg = load_config()
    assert cfg.tank.volume == pytest.approx(0.0568, abs=2e-4)
    rho = gas.density(cfg.tank.p0, cfg.tank.T0)
    assert rho == pytest.approx(19.65, rel=0.01)
    assert rho * cfg.tank.volume == pytest.approx(1.12, rel=0.01)


def test_nozzle_numbers_from_notes():
    pr = gas.psig_to_pa(186) / gas.P_ATM
    assert pr == pytest.approx(13.7, abs=0.1)
    assert gas.isentropic_work(293, pr) == pytest.approx(155e3, rel=0.01)
    c_ideal = gas.ideal_jet_speed(293, pr)
    assert c_ideal == pytest.approx(557, rel=0.01)
    assert (0.7 * c_ideal**2) ** 0.5 == pytest.approx(466, rel=0.01)
    M = gas.mach_from_pressure_ratio(pr)
    assert M == pytest.approx(2.36, abs=0.02)
    assert gas.area_ratio(M) == pytest.approx(2.31, abs=0.03)


def test_orifice_subsonic_continuous_at_choke():
    p0, T0, A = 5e5, 293, 1e-5
    pc = gas.critical_pressure_ratio() * p0
    assert gas.orifice_mdot(A, p0, T0, pc * 0.999) == pytest.approx(gas.orifice_mdot(A, p0, T0, pc * 1.001), rel=1e-3)
    assert gas.orifice_mdot(A, p0, T0, p0) == pytest.approx(0.0, abs=1e-12)
