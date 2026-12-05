import numpy as np
import pytest

from hackallax import gas, supply
from hackallax.config import notes_config


@pytest.fixture(scope="module")
def cfg():
    # checks the model against the design notes, so use the notes' assumptions
    return notes_config()


@pytest.fixture(scope="module")
def run(cfg):
    return supply.blowdown(cfg)


def test_start_state_matches_notes(cfg):
    s = supply.supply_state(cfg.tank.p0, cfg.tank.T0, cfg)
    assert gas.pa_to_psig(s.p_nozzle_in) == pytest.approx(186, abs=3)
    assert s.mdot == pytest.approx(0.030, abs=0.001)
    assert s.which_choked == "nozzle"
    # flows actually match across the two restrictions
    cda_r = cfg.supply.restriction_cd * np.pi * cfg.supply.restriction_d**2 / 4
    assert gas.orifice_mdot(cda_r, s.p_tank, s.T_tank, s.p_nozzle_in) == pytest.approx(s.mdot, rel=1e-6)


@pytest.mark.parametrize("t, tank, inlet, mdot", [(15, 132, 108, 0.019), (30, 78, 62, 0.013)])
def test_blowdown_matches_notes(run, t, tank, inlet, mdot):
    s = run.at(t)
    assert gas.pa_to_psig(s.p_tank) == pytest.approx(tank, abs=3)
    assert gas.pa_to_psig(s.p_nozzle_in) == pytest.approx(inlet, abs=3)
    assert s.mdot == pytest.approx(mdot, abs=0.001)


def test_mass_delivered_30s(run):
    assert run.mass_delivered[-1] == pytest.approx(0.6, abs=0.03)


def test_mass_conservation(cfg, run):
    # delivered mass equals the time integral of mdot
    assert np.trapezoid(run.mdot, run.t) == pytest.approx(run.mass_delivered[-1], rel=1e-3)
    # remaining mass is consistent with the tank state (ideal gas)
    m_gas = run.p_tank * cfg.tank.volume / (gas.R_AIR * run.T_tank)
    np.testing.assert_allclose(m_gas, run.mass_remaining, rtol=1e-9)
    assert run.mass_remaining[0] == pytest.approx(run.mass_remaining[-1] + run.mass_delivered[-1])
    # polytropic relation holds
    rho = run.p_tank / (gas.R_AIR * run.T_tank)
    np.testing.assert_allclose(run.p_tank / rho**cfg.tank.polytropic_n,
                               run.p_tank[0] / rho[0] ** cfg.tank.polytropic_n, rtol=1e-9)


def test_interp_and_at_agree(run):
    assert run.interp("p_tank", 12.34) == pytest.approx(run.at(12.34).p_tank, rel=1e-4)


def test_choke_moves_into_hose_with_big_throat(cfg):
    sw = supply.sweep_throat(cfg, np.array([3.0, 3.5, 6.0]) * 1e-3)
    assert sw.choke0[0] == "nozzle" and sw.choke0[1] == "nozzle"
    assert sw.choke0[2] in ("restriction", "both")
    # once the hose chokes, a bigger throat no longer adds flow, it only drops inlet pressure
    assert np.all(np.diff(sw.p_nozzle_in0) < 0)
    assert sw.mdot0[2] == pytest.approx(gas.orifice_mdot(
        cfg.supply.restriction_cd * np.pi * cfg.supply.restriction_d**2 / 4, cfg.tank.p0, cfg.tank.T0, 0.0), rel=1e-6)
    assert sw.jet_energy[1] > sw.jet_energy[2]


def test_restriction_choked_alone(cfg):
    import dataclasses
    c = dataclasses.replace(cfg, nozzle=dataclasses.replace(cfg.nozzle, throat_d=6e-3))
    s = supply.supply_state(cfg.tank.p0, cfg.tank.T0, c)
    assert s.which_choked in ("restriction", "both")
    # low tank pressure: nothing choked
    s2 = supply.supply_state(gas.psig_to_pa(5.0), 293.0, cfg)
    assert s2.which_choked == "none"


def test_polytropic_sensitivity_order(cfg):
    res = supply.polytropic_sensitivity(cfg)
    p_end = [res[n].p_tank[-1] for n in (1.0, 1.25, 1.4)]
    assert p_end[0] > p_end[1] > p_end[2]


def test_scfm_claim():
    # 4 mm Cd 1.0 is ~38 SCFM at 90 psig; with Cd 0.8 it is ~30 SCFM
    assert supply.restriction_scfm(np.pi * 4e-3**2 / 4) == pytest.approx(37.7, abs=0.5)
    assert supply.restriction_scfm(0.8 * np.pi * 4e-3**2 / 4) == pytest.approx(30.1, abs=0.5)


def test_fit_point_flow():
    cda = 0.8 * np.pi * 4e-3**2 / 4
    m = gas.orifice_mdot(cda, gas.psig_to_pa(90), 293.15, gas.P_ATM)
    fit = supply.fit_restriction(0.8, mdot=m, p_up_psig=90)
    assert fit.d_equiv == pytest.approx(4e-3, rel=1e-6)
    fit2 = supply.fit_restriction(0.8, scfm=gas.mdot_to_scfm(m), p_up_psig=90)
    assert fit2.d_equiv == pytest.approx(4e-3, rel=1e-6)
    # subsonic: known downstream pressure
    m3 = gas.orifice_mdot(cda, gas.psig_to_pa(20), 293.15, gas.P_ATM)
    assert supply.fit_restriction(0.8, mdot=m3, p_up_psig=20).d_equiv == pytest.approx(4e-3, rel=1e-6)


@pytest.mark.parametrize("with_nozzle", [False, True])
def test_fit_decay_curve(cfg, with_nozzle):
    d_true, cd = 3.2e-3, 0.8
    cda_true = cd * np.pi * d_true**2 / 4
    nozzle_cda = 0.95 * np.pi * 3.5e-3**2 / 4 if with_nozzle else None
    t = np.linspace(0, 40, 81)
    r = supply._blowdown_core(cfg.tank.volume, cfg.tank.p0, 293.0, 1.25, cda_true, nozzle_cda, gas.P_ATM, t)
    rng = np.random.default_rng(0)
    p_meas = gas.pa_to_psig(r.p_tank) + rng.normal(0, 0.3, t.size)
    fit = supply.fit_restriction(cd, t=t, p_tank_psig=p_meas, volume=cfg.tank.volume, T0=293.0,
                                 nozzle_cda=nozzle_cda)
    assert fit.d_equiv == pytest.approx(d_true, rel=0.02)
    assert fit.rms_residual_psi < 0.5


def test_fit_decay_with_n(cfg):
    cda_true = 0.8 * np.pi * 4e-3**2 / 4
    t = np.linspace(0, 60, 61)
    r = supply._blowdown_core(cfg.tank.volume, cfg.tank.p0, 293.0, 1.1, cda_true, None, gas.P_ATM, t)
    fit = supply.fit_restriction(0.8, t=t, p_tank_psig=gas.pa_to_psig(r.p_tank), volume=cfg.tank.volume,
                                 T0=293.0, fit_n=True)
    assert fit.cda == pytest.approx(cda_true, rel=0.01)
    assert fit.polytropic_n == pytest.approx(1.1, abs=0.02)


def _regulated(cfg, psig=120.0, dropout_psi=10.0, throat=None):
    import dataclasses
    c = dataclasses.replace(cfg, supply=dataclasses.replace(
        cfg.supply, regulator_p=gas.psig_to_pa(psig), regulator_dropout=dropout_psi * gas.PSI))
    if throat:
        c = dataclasses.replace(c, nozzle=dataclasses.replace(c.nozzle, throat_d=throat))
    return c


def test_regulator_holds_then_drops_out(cfg):
    c = _regulated(cfg, throat=4.0e-3)
    bd = supply.blowdown(c)
    assert bd.regulating[0] and not bd.regulating[-1]
    i_off = int(np.argmax(~bd.regulating))
    # outlet constant while regulating: nozzle inlet varies only through tank temperature
    p_in = bd.p_nozzle_in[:i_off]
    assert p_in.max() - p_in.min() < 0.02 * p_in.max()
    # drop-out happens when the tank reaches set + dropout
    assert gas.pa_to_psig(bd.p_tank[i_off]) == pytest.approx(130.0, abs=2.0)
    assert bd.p_nozzle_in[-1] < 0.8 * bd.p_nozzle_in[0]


def test_small_throat_regulates_whole_run(cfg):
    bd = supply.blowdown(_regulated(cfg, throat=2.5e-3))
    assert bd.regulating.all()
    assert bd.mdot.max() - bd.mdot.min() < 0.1 * bd.mdot.max()


def test_regulator_caps_nozzle_pressure(cfg):
    s = supply.supply_state(cfg.tank.p0, cfg.tank.T0, _regulated(cfg))
    assert s.regulating and s.p_regulated == pytest.approx(gas.psig_to_pa(120.0))
    assert s.p_nozzle_in < s.p_regulated
