"""608 deep-groove ball bearing analysis for the impulse wheel shaft.

Covers the generic "608-2RS" bearings the team is considering (8 x 22 x 7 mm, rubber
contact seals both sides, pre-greased, unknown precision grade) and compares them with
the plain bronze bushing option in the design notes.

What is here
------------
- Catalogue data for a 608 (`BallBearing`, `BEARING_608`).
- Lubricant viscosity vs temperature (ASTM D341 / Walther fit through 40 C and 100 C).
- Friction torque, two models:
    * SKF model (rolling, sliding, seal, drag terms with inlet shear heating and
      kinematic replenishment factors), `skf_friction`.
    * Palmgren (M0 + M1) plus the SKF seal term, `palmgren_friction`.
- Lubrication cases (a) sealed + grease, (a1) one seal removed, (b) seals removed or 2Z
  shields + grease, (c) light oil, (d) oil-flushed nearly dry.
- Load model for the wheel shaft: jet force, imbalance, belt shaft load, wheel weight,
  two-bearing reactions for overhung or straddle mounting.
- Speed, life, static safety, minimum-load (skid) and seal heating checks.
- Petroff bushing comparison.
- `bearing_loss_torque` / `bearing_loss_breakdown` for the system loss budget.
- Spin-down helpers to turn measured deceleration into bearing torque.

Units: the public API is SI (m, N, N m, rad/s, W, K or deg C where the name says).
The SKF and Palmgren formulas are written in their native catalogue units (N mm, mm,
r/min, mm^2/s) inside the private helpers and converted at the boundary.

Source status (read this before trusting a number)
--------------------------------------------------
The SKF product pages and distributor pages could not be fetched from the session
that wrote this (host blocked), so nothing below is `verified=True`. Catalogue values
are typical SKF figures for the 608 family. Several were corroborated by web-search
result snippets of RS Components listings (see `BEARING_608.notes`), which is weaker
than reading the SKF page. The SKF friction-model constants (R1, R2, S1, S2, KS1, KS2,
beta, K_rs, K_Z, kr) are from the SKF rolling bearings catalogue (PUB BU/P1 17000,
"Friction" chapter) as recalled, not re-read; check them against the catalogue before
relying on better than about +/-30 %. The answer to "are 608s suitable" does not hinge
on that level of accuracy.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Iterable, Sequence

import numpy as np

G = 9.81  # m/s^2

# ---------------------------------------------------------------------------
# Catalogue data
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BallBearing:
    """Single-row deep-groove ball bearing catalogue entry.

    Lengths in m, loads in N, speeds in r/min, mass in kg.
    The SKF geometry constants R1, R2, S1, S2 are dimensionless in the catalogue's
    N-mm-r/min-mm^2/s unit system.
    """

    designation: str
    d: float                 # bore [m]
    D: float                 # outside diameter [m]
    B: float                 # width [m]
    C: float                 # basic dynamic load rating [N]
    C0: float                # basic static load rating [N]
    Pu: float                # fatigue load limit [N]
    reference_speed: float   # thermal reference speed, open/shielded [r/min]
    limiting_speed: dict     # kinematic limiting speed by variant [r/min]
    d1: float                # inner ring shoulder diameter, seal counterface ds [m]
    D2: float                # outer ring recess diameter [m]
    mass: float              # [kg]
    grease: str              # factory grease description
    f0_iso: float            # ISO 76 calculation factor f0 (for Fa/C0 tables)
    kr: float                # SKF minimum load factor
    R1: float = 4.3e-7       # SKF rolling geometry constants, series 60 DGBB
    R2: float = 1.7
    S1: float = 4.75e-3      # SKF sliding geometry constants, series 60 DGBB
    S2: float = 3.6
    K_Z: float = 3.1         # SKF bearing-type constant for replenishment (DGBB)
    source: str = ""
    verified: bool = False
    notes: str = ""

    @property
    def dm(self) -> float:
        """Mean diameter (d + D)/2 [m]."""
        return 0.5 * (self.d + self.D)


BEARING_608 = BallBearing(
    designation="608 (SKF data; open / 2Z / 2RSL / 2RSH)",
    d=8e-3,
    D=22e-3,
    B=7e-3,
    C=3450.0,
    C0=1370.0,
    Pu=57.0,
    reference_speed=75_000.0,
    limiting_speed={
        "open": 48_000.0,
        "2Z": 38_000.0,      # metal shields, non-contact
        "2RSL": 38_000.0,    # SKF low-friction seal (very light / non-contact lip)
        "2RSH": 22_000.0,    # SKF contact seal; the generic "2RS" is this kind
        "2RS_generic": 22_000.0,  # assumption: same class as 2RSH, maybe lower
    },
    d1=12.1e-3,
    D2=19.0e-3,
    mass=0.012,
    grease="SKF standard for small DGBB: lithium soap, mineral base oil ~100 mm2/s at 40 C (e.g. MT33). "
           "Generic bearings: unknown, assume similar lithium/mineral, often heavier fill.",
    f0_iso=12.0,
    kr=0.025,
    source="SKF product pages https://www.skf.com/group/products/rolling-bearings/ball-bearings/"
           "deep-groove-ball-bearings/productid-608 (and -608-2Z, -608-2RSH, -608-2RSL); "
           "SKF Rolling bearings catalogue PUB BU/P1 17000 (friction, minimum load, constants). "
           "Not retrieved in this session: skf.com and rs-online.com were blocked.",
    verified=False,
    notes="Typical published SKF values, unverified. Corroborated only by web-search snippets of "
          "RS Components listings (uk.rs-online.com/web/p/ball-bearings/4419953 for 608-2RSH: "
          "C 3.45 kN, C0 1.37 kN, limiting 22,000 r/min; a plain 608 listing: C 3.45 kN, "
          "C0 1.37 kN, limiting 48,000 r/min; W 608-2Z stainless listing: limiting 38,000 r/min). "
          "Reference speed 75,000, Pu 57 N, d1, D2, mass, 2RSL speed and kr are from memory of "
          "the SKF catalogue. The SHKI generic bearing has no published ratings; chrome-steel "
          "608s from no-name makers are usually close on C/C0 but looser on precision, seal "
          "drag and grease fill.",
)


# ---------------------------------------------------------------------------
# Lubricants
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Lubricant:
    """Oil (or grease base oil) defined by kinematic viscosity at 40 and 100 C [mm^2/s]."""

    name: str
    nu40: float
    nu100: float
    density: float = 870.0  # kg/m^3

    def _walther(self) -> tuple[float, float]:
        t1, t2 = 313.15, 373.15
        z1 = math.log10(math.log10(self.nu40 + 0.7))
        z2 = math.log10(math.log10(self.nu100 + 0.7))
        b = (z1 - z2) / (math.log10(t2) - math.log10(t1))
        a = z1 + b * math.log10(t1)
        return a, b

    def nu(self, temp_C: float) -> float:
        """Kinematic viscosity [mm^2/s] at temp_C (ASTM D341 / Walther)."""
        a, b = self._walther()
        z = a - b * math.log10(temp_C + 273.15)
        return 10.0 ** (10.0 ** z) - 0.7

    def mu(self, temp_C: float) -> float:
        """Dynamic viscosity [Pa s]."""
        return self.nu(temp_C) * 1e-6 * self.density


GREASE_BASE_OIL = Lubricant("lithium grease, mineral base oil ISO VG ~100", 100.0, 10.0, 880.0)
GREASE_BASE_OIL_HEAVY = Lubricant("generic grease, heavy base oil ~150", 150.0, 14.5, 890.0)
OIL_VG22 = Lubricant("light machine / sewing machine oil, ISO VG 22", 22.0, 4.3, 865.0)
OIL_VG10 = Lubricant("instrument / spindle oil, ISO VG 10", 10.0, 2.65, 860.0)


# ---------------------------------------------------------------------------
# Lubrication cases
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LubeCase:
    """A bearing configuration + lubrication state.

    n_contact_seals: number of rubber contact lips rubbing (0, 1, 2).
    K_rs: SKF replenishment constant (3e-8 low-level oil bath / oil jet, 6e-8 grease and
          oil-air / oil-spot).
    churn: multiplier on the rolling term for grease churning (1.0 run-in; 2-3 for a fresh,
           heavily packed generic bearing during the first minutes).
    starvation: extra multiplier on the rolling term for a nearly dry bearing (assumption).
    palmgren_f0: Palmgren f0 for this lubrication (Harris / Schaeffler typical ranges).
    variant: key into BallBearing.limiting_speed.
    """

    key: str
    label: str
    lubricant: Lubricant
    n_contact_seals: int
    K_rs: float
    palmgren_f0: float
    variant: str
    churn: float = 1.0
    starvation: float = 1.0
    mu_ehl: float = 0.05   # SKF: 0.05 mineral oil, 0.04 synthetic

    @property
    def sealed(self) -> bool:
        return self.n_contact_seals > 0


CASES: dict[str, LubeCase] = {
    "a": LubeCase("a", "2RS as delivered: two contact seals, factory grease",
                  GREASE_BASE_OIL, 2, 6e-8, 1.5, "2RS_generic"),
    "a1": LubeCase("a1", "one contact seal removed (sealed side out), grease",
                   GREASE_BASE_OIL, 1, 6e-8, 1.5, "2RS_generic"),
    "b": LubeCase("b", "seals removed or 2Z shields, grease",
                  GREASE_BASE_OIL, 0, 6e-8, 1.5, "2Z"),
    "c": LubeCase("c", "seals removed, degreased, light oil ISO VG 22",
                  OIL_VG22, 0, 3e-8, 1.0, "open"),
    "d": LubeCase("d", "open, flushed, nearly dry film of ISO VG 10",
                  OIL_VG10, 0, 6e-8, 0.7, "open", starvation=0.6),
}

# Generic-bearing spread: cheap 608-2RS often have heavier grease fill, thicker base oil and
# tighter seal lips. Multipliers applied in `case_bounds`.
GENERIC_SEAL_RANGE = (0.6, 2.0)      # x SKF RSH seal moment
GENERIC_CHURN_RANGE = (1.0, 3.0)     # x rolling term while grease is still churning


# ---------------------------------------------------------------------------
# SKF friction model (catalogue units: N mm, mm, r/min, mm^2/s)
# ---------------------------------------------------------------------------

# Seal constants, SKF catalogue table "Seal frictional moment: exponent and constants",
# deep groove ball bearings. M_seal = KS1 * ds^beta + KS2 [N mm] for a bearing with two seals.
SEAL_CONSTANTS = {
    "RSH": {"beta": 2.25, "KS1": 0.028, "KS2": 2.0},   # contact seal, D <= 52 mm
    "RS1": {"beta": 2.25, "KS1": 0.023, "KS2": 2.0},   # contact seal, D <= 62 mm
    "RSL": {"beta": 0.0, "KS1": 0.0, "KS2": 0.0},      # low-friction seal, D <= 25 mm: ~0
    "Z": {"beta": 0.0, "KS1": 0.0, "KS2": 0.0},        # shields: no contact
}


def seal_moment_Nmm(bearing: BallBearing = BEARING_608, seal: str = "RSH",
                    n_seals: int = 2, factor: float = 1.0) -> float:
    """SKF seal frictional moment for one bearing [N mm]. Speed-independent in the model.

    The SKF value is for two seals; one seal gives half.
    """
    if n_seals <= 0:
        return 0.0
    c = SEAL_CONSTANTS[seal]
    ds = bearing.d1 * 1e3
    m2 = c["KS1"] * ds ** c["beta"] + c["KS2"]
    return factor * m2 * n_seals / 2.0


def _alpha_F(Fa: float, C0: float) -> float:
    """SKF contact angle under axial load [rad] for DGBB: 24.6 (Fa/C0)^0.24 deg."""
    if Fa <= 0:
        return 0.0
    return math.radians(24.6 * (Fa / C0) ** 0.24)


def skf_friction(n_rpm: float, Fr: float, Fa: float, case: LubeCase, temp_C: float = 30.0,
                 bearing: BallBearing = BEARING_608, seal_factor: float = 1.0,
                 churn: float | None = None) -> dict:
    """SKF four-term friction model for one deep-groove ball bearing.

    M = phi_ish * phi_rs * M_rr + M_sl + M_seal + M_drag

    Parameters
    ----------
    n_rpm : rotational speed [r/min]
    Fr, Fa : radial and axial load on this bearing [N]
    case : lubrication case
    temp_C : bearing operating temperature [deg C], sets the viscosity
    seal_factor : multiplier on the SKF RSH seal moment (generic seal spread)
    churn : override of case.churn

    Returns dict of moments in N m: rolling, sliding, seal, drag, total; plus the
    reduction factors and viscosity used.
    """
    n = max(abs(n_rpm), 1e-9)
    nu = case.lubricant.nu(temp_C)
    dm = bearing.dm * 1e3
    d, D = bearing.d * 1e3, bearing.D * 1e3
    aF = _alpha_F(Fa, bearing.C0)
    # rolling
    if Fa > 0:
        load_rr = Fr + bearing.R2 / math.sin(aF) * Fa
        load_sl = Fr ** 5 + bearing.S2 * dm ** 1.5 / math.sin(aF) * Fa ** 4
    else:
        load_rr = Fr
        load_sl = Fr ** 5
    G_rr = bearing.R1 * dm ** 1.96 * max(load_rr, 0.0) ** 0.54
    G_sl = bearing.S1 * dm ** -0.145 * max(load_sl, 0.0) ** (1.0 / 3.0)
    M_rr0 = G_rr * (nu * n) ** 0.6
    phi_ish = 1.0 / (1.0 + 1.84e-9 * (n * dm) ** 1.28 * nu ** 0.64)
    phi_rs = math.exp(-case.K_rs * nu * n * (d + D) * math.sqrt(bearing.K_Z / (2.0 * (D - d))))
    ch = case.churn if churn is None else churn
    M_rr = phi_ish * phi_rs * M_rr0 * ch * case.starvation
    # sliding
    phi_bl = math.exp(-2.6e-8 * (n * nu) ** 1.4 * dm)
    mu_sl = phi_bl * 0.15 + (1.0 - phi_bl) * case.mu_ehl
    M_sl = G_sl * mu_sl
    M_seal = seal_moment_Nmm(bearing, "RSH", case.n_contact_seals, seal_factor)
    # Drag: SKF's drag term is for oil bath / oil jet. None of these cases runs in an oil bath,
    # so it is zero. Grease churning is carried by `churn` instead.
    M_drag = 0.0
    tot = M_rr + M_sl + M_seal + M_drag
    return {
        "rolling": M_rr * 1e-3, "sliding": M_sl * 1e-3, "seal": M_seal * 1e-3,
        "drag": M_drag * 1e-3, "total": tot * 1e-3,
        "phi_ish": phi_ish, "phi_rs": phi_rs, "mu_sl": mu_sl, "nu_mm2s": nu,
    }


def palmgren_friction(n_rpm: float, Fr: float, Fa: float, case: LubeCase, temp_C: float = 30.0,
                      bearing: BallBearing = BEARING_608, seal_factor: float = 1.0) -> dict:
    """Palmgren friction for one bearing plus the SKF seal term [N m].

    M0 = 1e-7 f0 (nu n)^(2/3) dm^3        for nu n >= 2000   [N mm]
    M0 = 160e-7 f0 dm^3                    for nu n < 2000
    M1 = f1 P1 dm,  f1 = 0.0007 (P0/C0)^0.5 (Palmgren/Harris form for DGBB),
         P1 = max(3 Fa - 0.1 Fr, Fr), P0 = max(0.6 Fr + 0.5 Fa, Fr)
    f0 comes from the case (typical: 0.7 minimal oil, 1.0 oil drop, 1.5-2 grease).
    """
    n = abs(n_rpm)
    nu = case.lubricant.nu(temp_C)
    dm = bearing.dm * 1e3
    f0 = case.palmgren_f0
    vn = nu * n
    M0 = 1e-7 * f0 * vn ** (2.0 / 3.0) * dm ** 3 if vn >= 2000 else 160e-7 * f0 * dm ** 3
    M0 *= case.starvation
    P0 = max(0.6 * Fr + 0.5 * Fa, Fr)
    P1 = max(3.0 * Fa - 0.1 * Fr, Fr)
    f1 = 0.0007 * (P0 / bearing.C0) ** 0.5 if P0 > 0 else 0.0
    M1 = f1 * P1 * dm
    M_seal = seal_moment_Nmm(bearing, "RSH", case.n_contact_seals, seal_factor)
    return {"load_independent": M0 * 1e-3, "load_dependent": M1 * 1e-3,
            "seal": M_seal * 1e-3, "total": (M0 + M1 + M_seal) * 1e-3, "nu_mm2s": nu}


# ---------------------------------------------------------------------------
# System-budget API
# ---------------------------------------------------------------------------


def _case(case: str | LubeCase) -> LubeCase:
    return CASES[case] if isinstance(case, str) else case


def bearing_loss_breakdown(omega: float, case: str | LubeCase = "a", radial_load: float = 60.0,
                           axial_load: float = 0.0, temp_C: float = 30.0, n_bearings: int = 2,
                           model: str = "skf", seal_factor: float = 1.0) -> dict:
    """Friction torque and power of a set of identical bearings, by term.

    omega : shaft speed [rad/s]
    radial_load : radial load on EACH bearing [N] (use `shaft_reactions` for the split)
    axial_load : axial load on EACH bearing [N] (preload is seen by both; Turgo thrust by
                 the locating one, so pass the average or call per bearing)
    temp_C : bearing temperature [deg C]
    model : "skf" or "palmgren"

    Returns dict with per-term torques [N m] for all bearings combined, 'torque' [N m],
    'power' [W], and 'model'.
    """
    c = _case(case)
    n_rpm = abs(omega) * 30.0 / math.pi
    if model == "skf":
        r = skf_friction(n_rpm, radial_load, axial_load, c, temp_C, seal_factor=seal_factor)
        terms = ("rolling", "sliding", "seal", "drag")
    elif model == "palmgren":
        r = palmgren_friction(n_rpm, radial_load, axial_load, c, temp_C, seal_factor=seal_factor)
        terms = ("load_independent", "load_dependent", "seal")
    else:
        raise ValueError(model)
    out = {k: r[k] * n_bearings for k in terms}
    out["torque"] = r["total"] * n_bearings
    out["power"] = out["torque"] * abs(omega)
    out["model"] = model
    out["case"] = c.key
    out["nu_mm2s"] = r["nu_mm2s"]
    return out


def bearing_loss_torque(omega: float, case: str | LubeCase = "a", radial_load: float = 60.0,
                        axial_load: float = 0.0, temp_C: float = 30.0, n_bearings: int = 2) -> float:
    """Total bearing friction torque [N m] (SKF model) for n_bearings at omega [rad/s].

    radial_load and axial_load are per bearing [N]. See `bearing_loss_breakdown`.
    """
    return bearing_loss_breakdown(omega, case, radial_load, axial_load, temp_C, n_bearings)["torque"]


def case_bounds(omega: float, case: str, radial_load: float, axial_load: float = 0.0,
                temp_C: float = 30.0, n_bearings: int = 2) -> tuple[float, float, float]:
    """(low, nominal, high) loss power [W] including the generic-bearing spread.

    High: seal x2, grease churning x3 (fresh, overpacked), heavier base oil (150 mm2/s).
    Low: seal x0.6, run-in grease.
    """
    c = CASES[case]
    nom = bearing_loss_breakdown(omega, c, radial_load, axial_load, temp_C, n_bearings)["power"]
    lo = bearing_loss_breakdown(omega, c, radial_load, axial_load, temp_C, n_bearings,
                                seal_factor=GENERIC_SEAL_RANGE[0])["power"]
    hc = c
    if c.lubricant is GREASE_BASE_OIL:
        hc = replace(c, lubricant=GREASE_BASE_OIL_HEAVY, churn=GENERIC_CHURN_RANGE[1])
    elif c.key == "d":
        hc = replace(c, starvation=1.0)
    hi = bearing_loss_breakdown(omega, hc, radial_load, axial_load, temp_C, n_bearings,
                                seal_factor=GENERIC_SEAL_RANGE[1])["power"]
    return lo, nom, hi


# ---------------------------------------------------------------------------
# Loads on the wheel shaft
# ---------------------------------------------------------------------------


def jet_force(mdot: float = 0.030, c: float = 466.0, U: float = 0.0, k: float = 0.5,
              beta_deg: float = 15.0) -> float:
    """Tangential jet force on the buckets [N]: mdot (c - U)(1 + k cos beta).

    U = 0 gives the stall value (~21 N at start-of-run conditions); at U = 100 m/s it is ~16 N.
    """
    return mdot * (c - U) * (1.0 + k * math.cos(math.radians(beta_deg)))


def imbalance_force(m_kg: float, e_m: float, omega: float) -> float:
    """Rotating imbalance force m e omega^2 [N] (e.g. 1 g at 0.1 m, 10k rpm -> ~110 N)."""
    return m_kg * e_m * omega ** 2


def imbalance_force_iso(rotor_mass: float, G_mm_s: float, omega: float) -> float:
    """Imbalance force [N] for an ISO 21940 balance grade G [mm/s]: F = M (G/omega) omega^2."""
    return rotor_mass * (G_mm_s * 1e-3) * omega


@dataclass
class BeltDrive:
    """4:1 reduction from wheel (fast) to generator. The small pulley is on the wheel shaft.

    shaft_load_factor: installed shaft load / effective pull Fe. Assumptions:
      timing belt (HTD/GT2/T5) ~1.3-1.5 (low pretension, no slip needed);
      V-belt / poly-V ~2.0-2.5 (needs T1/T2 ~ 3-5 for grip at small wrap).
    The installed tension is set once for the peak torque and stays roughly constant through
    the run, so the shaft load does not fall with torque.
    """

    small_pitch_d: float = 0.0255     # m, e.g. HTD 5M 16T = 25.46 mm
    ratio: float = 4.0
    center_distance: float = 0.15     # m
    shaft_load_factor: float = 1.4    # timing belt

    @property
    def large_pitch_d(self) -> float:
        return self.small_pitch_d * self.ratio

    @property
    def wrap_small(self) -> float:
        """Wrap angle on the small pulley [rad]."""
        return math.pi - 2.0 * math.asin((self.large_pitch_d - self.small_pitch_d) / (2 * self.center_distance))

    def effective_pull(self, power: float, omega_wheel: float) -> float:
        """Fe = 2 T / d_small [N] for wheel power [W] at omega_wheel [rad/s]."""
        return 2.0 * power / omega_wheel / self.small_pitch_d

    def shaft_load(self, power: float = 1750.0, omega_wheel: float = 10_000 * math.pi / 30) -> float:
        """Radial load on the wheel shaft from the belt [N].

        Uses shaft_load_factor * Fe * sin(wrap/2), the usual T1+T2 vector sum approximation.
        """
        return self.shaft_load_factor * self.effective_pull(power, omega_wheel) * math.sin(self.wrap_small / 2)


TIMING_BELT = BeltDrive()
V_BELT = BeltDrive(small_pitch_d=0.030, shaft_load_factor=2.2)


@dataclass
class PointLoad:
    """Radial load at axial position x [m] along the shaft, components fy, fz [N]."""

    x: float
    fy: float
    fz: float


def shaft_reactions(x_a: float, x_b: float, loads: Iterable[PointLoad]) -> tuple[float, float]:
    """Radial reaction magnitudes [N] at bearings A (x_a) and B (x_b) for a simply supported shaft.

    Loads may be anywhere: between the bearings (straddle) or outside (overhung).
    """
    L = x_b - x_a
    if L <= 0:
        raise ValueError("x_b must exceed x_a")
    Ay = Az = By = Bz = 0.0
    for p in loads:
        # moments about A
        b = (p.x - x_a) / L
        By += p.fy * b
        Bz += p.fz * b
        Ay += p.fy * (1 - b)
        Az += p.fz * (1 - b)
    return math.hypot(Ay, Az), math.hypot(By, Bz)


@dataclass
class WheelShaft:
    """Wheel shaft load case. Axial positions measured from bearing A [m].

    Default: wheel overhung 25 mm outboard of bearing A, bearings 40 mm apart, pulley
    overhung 15 mm outboard of bearing B. Straddle: set wheel_x between 0 and bearing_span.
    Jet force acts horizontally (y), wheel weight down (-z), belt pull horizontal (+y, worst
    case: same direction as the jet reaction at the hub), imbalance added in phase with the
    jet (worst instant).
    """

    bearing_span: float = 0.040
    wheel_x: float = -0.025
    pulley_x: float = 0.055
    wheel_mass: float = 0.3
    rpm: float = 10_000.0
    power: float = 1750.0
    jet_mdot: float = 0.030
    jet_c: float = 466.0
    wheel_pitch_d: float = 0.200
    imbalance_kg_m: float = 0.0       # m*e [kg m]; 1 g at 100 mm = 1e-4
    belt: BeltDrive = field(default_factory=BeltDrive)
    belt_direction_deg: float = 0.0   # 0 = +y (with jet), 180 = opposing
    axial: float = 0.0                # Turgo ~5 N, plus preload

    @property
    def omega(self) -> float:
        return self.rpm * math.pi / 30.0

    def loads(self) -> list[PointLoad]:
        U = self.omega * self.wheel_pitch_d / 2
        fj = jet_force(self.jet_mdot, self.jet_c, min(U, self.jet_c))
        fi = self.imbalance_kg_m * self.omega ** 2
        fb = self.belt.shaft_load(self.power, self.omega)
        th = math.radians(self.belt_direction_deg)
        return [
            PointLoad(self.wheel_x, fj + fi, -self.wheel_mass * G),
            PointLoad(self.pulley_x, fb * math.cos(th), fb * math.sin(th)),
        ]

    def reactions(self) -> tuple[float, float]:
        return shaft_reactions(0.0, self.bearing_span, self.loads())


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def speed_factor(n_rpm: float, bearing: BallBearing = BEARING_608) -> float:
    """n dm [mm/min] with dm in mm."""
    return n_rpm * bearing.dm * 1e3


def seal_lip_speed(n_rpm: float, bearing: BallBearing = BEARING_608) -> float:
    """Sliding speed at the contact-seal lip [m/s] (lip on inner ring shoulder ds = d1)."""
    return math.pi * bearing.d1 * n_rpm / 60.0


def speed_check(speeds_rpm: Sequence[float], bearing: BallBearing = BEARING_608) -> list[dict]:
    """Fraction of limiting speed for each variant at each speed."""
    out = []
    for n in speeds_rpm:
        row = {"rpm": n, "n_dm": speed_factor(n, bearing), "lip_m_s": seal_lip_speed(n, bearing)}
        for v, lim in bearing.limiting_speed.items():
            row[v] = n / lim
        out.append(row)
    return out


def l10_hours(P: float, n_rpm: float, bearing: BallBearing = BEARING_608) -> float:
    """Basic rating life L10h [h] = (C/P)^3 * 1e6 / (60 n)."""
    return (bearing.C / max(P, 1e-9)) ** 3 * 1e6 / (60.0 * n_rpm)


def equivalent_dynamic_load(Fr: float, Fa: float, bearing: BallBearing = BEARING_608) -> float:
    """P [N] for a DGBB, normal clearance (ISO 281 table, interpolated on f0 Fa / C0)."""
    if Fa <= 0:
        return Fr
    x = bearing.f0_iso * Fa / bearing.C0
    tab_x = [0.172, 0.345, 0.689, 1.03, 1.38, 2.07, 3.45, 5.17, 6.89]
    tab_e = [0.19, 0.22, 0.26, 0.28, 0.30, 0.34, 0.38, 0.42, 0.44]
    tab_y = [2.30, 1.99, 1.71, 1.55, 1.45, 1.31, 1.15, 1.04, 1.00]
    e = float(np.interp(x, tab_x, tab_e))
    Y = float(np.interp(x, tab_x, tab_y))
    if Fa / max(Fr, 1e-9) <= e:
        return Fr
    return 0.56 * Fr + Y * Fa


def static_safety(Fr: float, Fa: float = 0.0, bearing: BallBearing = BEARING_608) -> float:
    """s0 = C0 / P0, P0 = max(0.6 Fr + 0.5 Fa, Fr)."""
    return bearing.C0 / max(0.6 * Fr + 0.5 * Fa, Fr, 1e-9)


def minimum_radial_load(n_rpm: float, nu_mm2s: float, bearing: BallBearing = BEARING_608) -> float:
    """SKF minimum radial load to avoid skidding [N]: Frm = kr (nu n/1000)^(2/3) (dm/100)^2 kN."""
    return 1e3 * bearing.kr * (nu_mm2s * n_rpm / 1000.0) ** (2.0 / 3.0) * (bearing.dm * 1e3 / 100.0) ** 2


def recommended_axial_preload(bearing: BallBearing = BEARING_608, k: float = 0.005) -> float:
    """SKF spring preload guideline for DGBB F = k d [kN, d in mm], k = 0.005-0.01 [N]."""
    return k * bearing.d * 1e3 * 1e3


def run_profile_rpm(t: np.ndarray, rpm_start: float = 9_600.0, rpm_end: float = 3_100.0,
                    duration: float = 30.0) -> np.ndarray:
    """Exponential speed decay through the run, matching the notes (9,600 -> 5,700 -> 3,100)."""
    tau = duration / math.log(rpm_start / rpm_end)
    return rpm_start * np.exp(-np.asarray(t) / tau)


def run_energy(case: str, radial_load: float, axial_load: float = 0.0, rpm_start: float = 9_600.0,
               rpm_end: float = 3_100.0, duration: float = 30.0, temp_C: float = 30.0,
               n_bearings: int = 1, term: str = "torque") -> float:
    """Energy dissipated over a run [J] by n_bearings (term: 'torque' for total, or 'seal')."""
    t = np.linspace(0.0, duration, 301)
    n = run_profile_rpm(t, rpm_start, rpm_end, duration)
    w = n * math.pi / 30.0
    p = np.array([bearing_loss_breakdown(wi, case, radial_load, axial_load, temp_C, n_bearings)[term] * wi
                  for wi in w])
    return float(np.trapezoid(p, t))


@dataclass
class ThermalMass:
    """Heat capacity [J/K] lumped with a bearing during a short run."""

    bearing: float = BEARING_608.mass * 460.0          # 12 g steel
    shaft_share: float = 0.010 * 460.0                 # ~10 g of 8 mm shaft near each bearing
    housing_share: float = 0.0                          # e.g. 20 g aluminum: 0.020*900 = 18 J/K

    @property
    def total(self) -> float:
        return self.bearing + self.shaft_share + self.housing_share


def run_temperature_rise(case: str, radial_load: float, axial_load: float = 0.0,
                         rpm_start: float = 9_600.0, rpm_end: float = 3_100.0, duration: float = 30.0,
                         thermal: ThermalMass | None = None) -> dict:
    """Adiabatic temperature rise of one bearing over a run [K], plus a lip excess estimate.

    Bulk: all friction heat of one bearing into its lumped thermal mass (no loss to air, an
    upper bound for 30 s). Lip excess: the lip-to-ring contact band (width ~0.3 mm) on a
    steel inner ring, steady strip-source estimate dT ~ q w / (pi k) * (1 + ln(2 B / w)),
    evaluated at the start-of-run speed. Rough, order-of-magnitude only.
    """
    th = thermal or ThermalMass()
    E = run_energy(case, radial_load, axial_load, rpm_start, rpm_end, duration)
    dT_bulk = E / th.total
    w_lip = 0.3e-3
    k_steel = 45.0
    om = rpm_start * math.pi / 30
    p_seal = bearing_loss_breakdown(om, case, radial_load, axial_load, 30.0, 1)["seal"] * om
    n_lips = max(CASES[case].n_contact_seals, 1)
    q = p_seal / n_lips / (math.pi * BEARING_608.d1 * w_lip)
    dT_lip = q * w_lip / (math.pi * k_steel) * (1.0 + math.log(2 * BEARING_608.B / w_lip)) if p_seal > 0 else 0.0
    return {"energy_J": E, "dT_bulk_K": dT_bulk, "dT_lip_excess_K": dT_lip,
            "seal_power_start_W": p_seal, "thermal_mass_J_K": th.total}


# ---------------------------------------------------------------------------
# Bushing comparison (Petroff)
# ---------------------------------------------------------------------------


@dataclass
class Bushing:
    """Plain bronze bushing per the design notes. Lengths [m]."""

    shaft_d: float = 8e-3
    length: float = 14e-3
    diametral_clearance: float = 0.016e-3
    lubricant: Lubricant = OIL_VG22
    mass: float = 0.006   # kg bronze, 8x12x14 mm

    def torque(self, omega: float, temp_C: float = 30.0) -> float:
        """Petroff torque [N m]: T = 2 pi mu R^3 L omega / c_radial."""
        R = self.shaft_d / 2
        c = self.diametral_clearance / 2
        return 2 * math.pi * self.lubricant.mu(temp_C) * R ** 3 * self.length * abs(omega) / c

    def power(self, omega: float, temp_C: float = 30.0) -> float:
        return self.torque(omega, temp_C) * abs(omega)


# ---------------------------------------------------------------------------
# Spin-down measurement helpers
# ---------------------------------------------------------------------------


def disc_inertia(mass: float, outer_r: float, inner_r: float = 0.0) -> float:
    """Polar moment of inertia of a disc or ring [kg m^2]."""
    return 0.5 * mass * (outer_r ** 2 + inner_r ** 2)


def disc_windage_torque(radius: float, omega: float, rho: float = 1.2, nu_air: float = 1.5e-5) -> float:
    """Free-disc windage torque, both faces [N m]. Laminar Cm = 3.87/sqrt(Re), turbulent
    Cm = 0.146 Re^-0.2 (von Karman / Theodorsen-Regier); M = 0.5 rho omega^2 R^5 Cm."""
    Re = abs(omega) * radius ** 2 / nu_air
    if Re < 1:
        return 0.0
    Cm = 3.87 / math.sqrt(Re) if Re < 3e5 else 0.146 * Re ** -0.2
    return 0.5 * rho * omega ** 2 * radius ** 5 * Cm


def torque_from_spindown(t: np.ndarray, rpm: np.ndarray, inertia: float, deg: int = 3,
                         disc_radius: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Drag torque vs speed from a coast-down record.

    Fits rpm(t) with a polynomial of degree `deg`, differentiates, T = -I d(omega)/dt.
    If disc_radius is given the free-disc windage estimate is subtracted.
    Returns (omega [rad/s], torque [N m]) at the sample times.
    """
    t = np.asarray(t, float)
    w = np.asarray(rpm, float) * math.pi / 30
    p = np.polyfit(t, w, deg)
    wf = np.polyval(p, t)
    T = -inertia * np.polyval(np.polyder(p), t)
    if disc_radius is not None:
        T = T - np.array([disc_windage_torque(disc_radius, wi) for wi in wf])
    return wf, T


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------

TABLE_RPM = (3_000, 6_000, 10_000, 14_000, 20_000)


def loss_table(radial_load: float | tuple[float, float], axial_load: float = 0.0, temp_C: float = 30.0,
               rpms: Sequence[float] = TABLE_RPM, model: str = "skf") -> dict[str, list[float]]:
    """Loss power [W] for 2 bearings, every case, at each speed.

    radial_load: one value (same on both bearings) or (Fr_A, Fr_B) [N].
    """
    loads = (radial_load, radial_load) if np.isscalar(radial_load) else tuple(radial_load)
    out = {}
    for key in CASES:
        out[key] = [sum(bearing_loss_breakdown(n * math.pi / 30, key, Fr, axial_load, temp_C, 1,
                                               model=model)["power"] for Fr in loads) for n in rpms]
    return out


def _demo() -> None:
    b = BEARING_608
    print(f"{b.designation}: d={b.d*1e3:.0f} D={b.D*1e3:.0f} B={b.B*1e3:.0f} mm, dm={b.dm*1e3:.1f} mm, "
          f"C={b.C:.0f} N, C0={b.C0:.0f} N, verified={b.verified}")
    print("  limiting speeds:", {k: int(v) for k, v in b.limiting_speed.items()})

    ws = WheelShaft()
    Ra, Rb = ws.reactions()
    print("\nLoads at 10,000 rpm, 1.75 kW, overhung wheel, timing belt:")
    print(f"  jet force {jet_force(U=ws.omega*0.1):.1f} N, belt shaft load {ws.belt.shaft_load(ws.power, ws.omega):.0f} N "
          f"(Fe {ws.belt.effective_pull(ws.power, ws.omega):.0f} N), wrap {math.degrees(ws.belt.wrap_small):.0f} deg")
    print(f"  reactions A {Ra:.0f} N, B {Rb:.0f} N")
    st = replace(ws, wheel_x=0.020)
    print(f"  straddle (wheel mid-span): A {st.reactions()[0]:.0f} N, B {st.reactions()[1]:.0f} N")
    print(f"  imbalance 1 g at 100 mm: {imbalance_force(1e-3, 0.1, ws.omega):.0f} N at 10k, "
          f"{imbalance_force(1e-3, 0.1, 30000*math.pi/30):.0f} N at 30k; "
          f"G6.3 0.3 kg wheel: {imbalance_force_iso(0.3, 6.3, ws.omega):.1f} N")
    Fr = 0.5 * (Ra + Rb)

    print(f"\nLoss power [W], 2 bearings, SKF model, Fr = {Ra:.0f} / {Rb:.0f} N, Fa=0, 30 C:")
    print("case  " + "".join(f"{n:>9,d}" for n in TABLE_RPM) + "   description")
    for key, row in loss_table((Ra, Rb)).items():
        print(f"{key:<5} " + "".join(f"{p:9.1f}" for p in row) + "   " + CASES[key].label)
    print("Palmgren + SKF seal term, same loads:")
    for key, row in loss_table((Ra, Rb), model="palmgren").items():
        print(f"{key:<5} " + "".join(f"{p:9.1f}" for p in row))
    bu = Bushing()
    print("bush  " + "".join(f"{2*bu.power(n*math.pi/30):9.1f}" for n in TABLE_RPM)
          + "   2 bronze bushings, Petroff, VG22, 8 x 14 mm, 0.016 mm clearance")

    print("\nGeneric-bearing range at 10,000 rpm (low / nominal / high, W):")
    for key in CASES:
        lo, nom, hi = case_bounds(10_000 * math.pi / 30, key, Fr)
        print(f"  {key:<3} {lo:6.1f} {nom:6.1f} {hi:6.1f}")

    print("\nSpeed check (fraction of limiting speed):")
    for row in speed_check([10_000, 14_000, 17_000, 20_000, 30_000, 35_000]):
        print(f"  {row['rpm']:>6,.0f} rpm n*dm={row['n_dm']:>8,.0f} lip {row['lip_m_s']:4.1f} m/s  "
              + " ".join(f"{k}={row[k]:.2f}" for k in b.limiting_speed))

    print("\nRun heating, one bearing, 9,600 -> 3,100 rpm over 30 s (adiabatic):")
    for key in CASES:
        r = run_temperature_rise(key, Fr)
        print(f"  {key:<3} E={r['energy_J']:6.0f} J  bulk dT={r['dT_bulk_K']:5.1f} K  "
              f"lip excess ~{r['dT_lip_excess_K']:4.1f} K")

    print("\nAxial preload effect at 10,000 rpm, 2 bearings, case c / case a [W]:")
    for fa in (0.0, 5.0, 20.0, 50.0):
        pc = sum(bearing_loss_breakdown(ws.omega, "c", F, fa, 30.0, 1)["power"] for F in (Ra, Rb))
        pa = sum(bearing_loss_breakdown(ws.omega, "a", F, fa, 30.0, 1)["power"] for F in (Ra, Rb))
        print(f"  Fa={fa:4.0f} N: {pc:5.1f} / {pa:5.1f}")

    P = equivalent_dynamic_load(Rb, 5.0)
    print(f"\nLife: P={P:.0f} N at bearing B, L10h at 10k rpm = {l10_hours(P, 10_000):,.0f} h")
    fi30 = imbalance_force(1e-3, 0.1, 30_000 * math.pi / 30)
    print(f"Static safety with 1 g@100 mm at 30k rpm (overhung, wheel load amplified): "
          f"s0 = {static_safety(shaft_reactions(0, 0.04, [PointLoad(-0.025, fi30, 0)])[0]):.2f}")
    for key in ("a", "c", "d"):
        nu = CASES[key].lubricant.nu(30.0)
        print(f"Min radial load case {key} (nu={nu:.0f} mm2/s): "
              + ", ".join(f"{n/1000:.0f}k: {minimum_radial_load(n, nu):.0f} N" for n in (3000, 10000, 20000)))
    print(f"SKF spring preload guideline: {recommended_axial_preload(k=0.005):.0f}-"
          f"{recommended_axial_preload(k=0.01):.0f} N")


if __name__ == "__main__":
    _demo()
