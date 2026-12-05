"""Air properties, unit conversions and ideal-gas compressible flow relations.

Everything is SI. Pressures are absolute Pa unless a name says otherwise.
Functions accept floats or numpy arrays.
"""
from __future__ import annotations

import numpy as np

GAMMA = 1.4            # ratio of specific heats for air
R_AIR = 287.0          # J/(kg K)
CP = GAMMA * R_AIR / (GAMMA - 1.0)   # ~1004.5 J/(kg K)
P_ATM = 101_325.0      # Pa
T_STD = 293.15         # K, used for "room temperature" defaults

PSI = 6_894.757        # Pa per psi
GALLON = 3.785_411_784e-3  # m^3 per US gallon
INCH = 0.0254
SCFM_RHO = 1.204       # kg/m^3, standard air density used for SCFM (20 C, 1 atm)
CFM = 0.028_316_846_592 / 60.0  # m^3/s per ft^3/min

# ---- unit conversions -------------------------------------------------------

def psig_to_pa(psig):
    return np.asarray(psig) * PSI + P_ATM if np.ndim(psig) else psig * PSI + P_ATM


def pa_to_psig(pa):
    return (np.asarray(pa) - P_ATM) / PSI if np.ndim(pa) else (pa - P_ATM) / PSI


def rpm_to_rad_s(rpm):
    return rpm * np.pi / 30.0


def rad_s_to_rpm(omega):
    return omega * 30.0 / np.pi


def mdot_to_scfm(mdot):
    return mdot / SCFM_RHO / CFM


def scfm_to_mdot(scfm):
    return scfm * CFM * SCFM_RHO


def density(p, T, R=R_AIR):
    """Ideal-gas density [kg/m^3]."""
    return p / (R * T)

# ---- isentropic / choked flow -----------------------------------------------

def critical_pressure_ratio(gamma=GAMMA):
    """p*/p0 at the throat when choked (~0.528 for air)."""
    return (2.0 / (gamma + 1.0)) ** (gamma / (gamma - 1.0))


def choked_flux_constant(gamma=GAMMA, R=R_AIR):
    """K in mdot = K * Cd * A * p0 / sqrt(T0). ~0.0404 for air."""
    return np.sqrt(gamma / R) * (2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (2.0 * (gamma - 1.0)))


def orifice_mdot(A, p0, T0, p_back, Cd=1.0, gamma=GAMMA, R=R_AIR):
    """Mass flow [kg/s] through an orifice of area A, choked or subsonic.

    p0, T0 are upstream stagnation conditions, p_back is the downstream static pressure.
    """
    p0 = np.asarray(p0, dtype=float)
    pr = np.clip(np.asarray(p_back, dtype=float) / p0, 0.0, 1.0)
    pr_crit = critical_pressure_ratio(gamma)
    choked = Cd * A * p0 * choked_flux_constant(gamma, R) / np.sqrt(T0)
    pr_eff = np.maximum(pr, pr_crit)
    sub = Cd * A * p0 / np.sqrt(R * T0) * np.sqrt(
        2.0 * gamma / (gamma - 1.0) * (pr_eff ** (2.0 / gamma) - pr_eff ** ((gamma + 1.0) / gamma))
    )
    out = np.where(pr <= pr_crit, choked, sub)
    return float(out) if out.ndim == 0 else out


def isentropic_work(T0, pressure_ratio, gamma=GAMMA, cp=CP):
    """Ideal specific expansion work w = cp T0 (1 - PR^-(g-1)/g) [J/kg]. PR = p0/p_exit."""
    return cp * T0 * (1.0 - np.power(pressure_ratio, -(gamma - 1.0) / gamma))


def ideal_jet_speed(T0, pressure_ratio, gamma=GAMMA, cp=CP):
    """c = sqrt(2 w) [m/s] for full isentropic expansion to the exit pressure."""
    return np.sqrt(2.0 * isentropic_work(T0, pressure_ratio, gamma, cp))


def mach_from_pressure_ratio(pressure_ratio, gamma=GAMMA):
    """Mach number of a fully expanded jet given p0/p."""
    return np.sqrt(2.0 / (gamma - 1.0) * (np.power(pressure_ratio, (gamma - 1.0) / gamma) - 1.0))


def area_ratio(M, gamma=GAMMA):
    """A/A* for isentropic flow at Mach M."""
    M = np.asarray(M, dtype=float)
    t = 2.0 / (gamma + 1.0) * (1.0 + 0.5 * (gamma - 1.0) * M * M)
    out = t ** ((gamma + 1.0) / (2.0 * (gamma - 1.0))) / M
    return float(out) if out.ndim == 0 else out


def static_temperature(T0, M, gamma=GAMMA):
    return T0 / (1.0 + 0.5 * (gamma - 1.0) * np.asarray(M) ** 2)


def air_viscosity(T):
    """Dynamic viscosity of air [Pa s], Sutherland's law."""
    return 1.716e-5 * (T / 273.15) ** 1.5 * (273.15 + 110.4) / (T + 110.4)
