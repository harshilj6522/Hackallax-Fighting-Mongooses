import numpy as np
import pytest

from hackallax import gas, nozzle


def test_jet_numbers_from_notes():
    js = nozzle.jet_state(gas.psig_to_pa(186.0), 293.0, throat_d=3.5e-3, ke_efficiency=0.70)
    assert js.pressure_ratio == pytest.approx(13.7, abs=0.1)
    assert js.c_ideal == pytest.approx(557, rel=0.01)
    assert js.c == pytest.approx(466, rel=0.01)
    assert js.mach_expanded == pytest.approx(2.36, abs=0.02)
    assert js.area_ratio_expanded == pytest.approx(2.31, abs=0.03)
    assert js.d_expanded == pytest.approx(5.3e-3, abs=0.1e-3)
    assert js.mdot == pytest.approx(0.030, abs=0.001)
    assert js.expansion == "under"
    assert js.mach_exit == pytest.approx(1.0)
    assert js.jet_power == pytest.approx(0.5 * js.mdot * js.c**2)


def test_vectorized_and_subsonic():
    p0 = gas.psig_to_pa(np.array([5.0, 62.0, 186.0]))
    js = nozzle.jet_state(p0, 293.0, throat_d=3.5e-3, ke_efficiency=0.7)
    assert js.c.shape == (3,)
    assert list(js.expansion) == ["subsonic", "under", "under"]
    assert js.d_expanded[0] == pytest.approx(3.5e-3)
    assert np.all(np.diff(js.mdot) > 0)


def test_converging_thrust_ideal():
    # ideal choked converging nozzle: F = p0 A* (g+1) (2/(g+1))^(g/(g-1)) - p_amb A*
    g = gas.GAMMA
    p0, A = gas.psig_to_pa(150.0), np.pi * 3.5e-3**2 / 4
    js = nozzle.jet_state(p0, 293.0, throat_d=3.5e-3, ke_efficiency=1.0, cd=1.0)
    F_ideal = p0 * A * (2 / (g + 1)) ** (g / (g - 1)) * (g + 1) - gas.P_ATM * A
    assert js.thrust == pytest.approx(F_ideal, rel=1e-3)


def test_matched_cd_nozzle():
    p0 = gas.psig_to_pa(115.0)
    dd = nozzle.design_diverging_section(p0, 293.0, 3.5e-3, half_angle_deg=8.0)
    js = nozzle.jet_state(p0, 293.0, throat_d=3.5e-3, ke_efficiency=1.0, exit_d=dd.exit_d)
    assert js.expansion == "matched"
    assert js.p_exit == pytest.approx(gas.P_ATM, rel=1e-3)
    assert js.mach_exit == pytest.approx(dd.exit_mach, rel=1e-4)
    assert dd.length == pytest.approx((dd.exit_d - 3.5e-3) / 2 / np.tan(np.radians(8.0)))
    # over-expanded at the end of the run (62 psig) but not separated
    assert dd.expansion[0] == "over" and not dd.separation_likely.any()
    # ideal thrust gain at design and above, loss well below
    assert dd.thrust_cd[-1] > dd.thrust_converging[-1]


def test_separation_flag_for_oversized_exit():
    dd = nozzle.design_diverging_section(gas.psig_to_pa(186.0), 293.0, 3.5e-3,
                                         p0_offdesign=gas.psig_to_pa(np.array([30.0, 186.0])))
    assert dd.separation_likely[0] and not dd.separation_likely[1]
    assert dd.exit_d == pytest.approx(5.3e-3, abs=0.1e-3)


def test_jet_spread():
    d = 5.3e-3
    assert nozzle.jet_spread(0.0, d) == pytest.approx(d)
    s = nozzle.jet_spread(np.array([0.010, 0.015, 0.1]), d)
    assert np.all(np.diff(s) > 0)
    assert 6.0e-3 < s[1] < 7.0e-3
