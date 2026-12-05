"""Impulse wheel geometry sizing: Pelton buckets, Turgo blades, nozzle placement, envelope.

All lengths are metres and angles degrees unless a name says otherwise; `export_parameters`
converts to mm for CAD. Sources are cited per rule; "rule of thumb" marks numbers that are
engineering judgement for this small air wheel rather than a published rule.

Coordinate frame (used by the nozzle / exhaust functions): wheel axis = z, wheel rotates so
the blade at the top (azimuth 0) moves in +x. Azimuth theta is measured in the direction of
rotation from the jet tangent point. A point on the pitch circle is
r_p (sin theta, cos theta, 0) and the blade motion direction there is (cos theta, -sin theta, 0).
The jet travels in +x along y = r_p (Pelton: in the wheel mid-plane z = 0; Turgo: inclined at
alpha to the wheel plane, hitting the inlet face z = 0).
"""
from __future__ import annotations

import csv
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Sequence

import numpy as np

from . import wheel as wheel_mod

PELTON_SPLITTER_DEFLECTION_DEG = 165.0   # design notes (beta = 15 deg from full reversal)


@dataclass
class Range:
    """min / nominal / max of a sized dimension [m]."""
    min: float
    nom: float
    max: float

    @classmethod
    def of(cls, d: float, lo: float, hi: float) -> "Range":
        return cls(lo * d, 0.5 * (lo + hi) * d, hi * d)


# ---- Pelton bucket count rules -----------------------------------------------

def tygun_bucket_count(pitch_d: float, jet_d: float) -> float:
    """Tygun's empirical bucket count z = 0.5 m + 15, m = D/d (not rounded).

    Quoted in Pelton design texts, e.g. the NPTEL notes ch. 7.5
    (https://archive.nptel.ac.in/content/storage2/courses/112104117/chapter_7/7_5.html)
    and the design notes. D = 200 mm, d = 6 mm -> m = 33.3, z = 31.7.
    """
    return 0.5 * pitch_d / jet_d + 15.0


def _phi(pitch_r: float, tip_r: float, y: float) -> float:
    """Half-angle [rad] at which the bucket tip circle crosses a jet streamline at distance
    r_p + y from the wheel centre."""
    return math.acos(min(1.0, (pitch_r + y) / tip_r))


def max_bucket_pitch_angle(pitch_r: float, tip_r: float, jet_d: float, U_over_c: float,
                           y: float | None = None) -> float:
    """Largest bucket pitch angle [rad] for which no jet escapes between buckets.

    Standard Pelton bucket-pitch (jet interception) check, as treated in Pelton design texts
    (e.g. Nechleba, "Hydraulic Turbines"; Zhang, "Pelton Turbines", Springer 2016). Derivation
    for one jet streamline a distance r_p + y from the wheel centre (y = +d/2 is the outer edge):

    * The bucket tip circle (radius R_a) meets the streamline at azimuth -phi (entry) and +phi
      (exit) about the jet tangent point, cos(phi) = (r_p + y)/R_a; the chord between them is
      2 R_a sin(phi).
    * At t = 0 the tip of bucket i+1 cuts the streamline at -phi. The particle just ahead of it
      can only be caught by the leading bucket i, which is then at -phi + delta (delta =
      pitch angle 2 pi / z).
    * The particle (speed c) needs t_p = 2 R_a sin(phi) / c to reach the exit point; bucket i's
      tip needs t_b = (2 phi - delta)/omega to get there. Interception requires t_p <= t_b:

          delta <= delta_max = 2 phi - 2 (U/c) (R_a / r_p) sin(phi),     U = omega r_p.

    delta_max grows with phi, so the outer streamline (y = +d/2, smallest phi) is critical
    (default). It shrinks with U/c, so use the highest U/c the wheel will run at. This is the
    marginal case (particle meets the bucket exactly at the tip as it leaves the jet); keep a
    margin, and note the lip notch delays the cut slightly (ignored here).
    """
    y = 0.5 * jet_d if y is None else y
    phi = _phi(pitch_r, tip_r, y)
    return 2.0 * phi - 2.0 * U_over_c * (tip_r / pitch_r) * math.sin(phi)


def min_bucket_count(pitch_r: float, tip_r: float, jet_d: float, U_over_c_max: float) -> int:
    """Minimum bucket count from the jet interception criterion, ceil(2 pi / delta_max)."""
    dmax = max_bucket_pitch_angle(pitch_r, tip_r, jet_d, U_over_c_max)
    if dmax <= 0:
        raise ValueError("no bucket count intercepts the jet at this U/c; raise tip radius")
    return int(math.ceil(2.0 * math.pi / dmax - 1e-9))


def pelton_jet_capture(U_over_c, z: int, pitch_r: float, tip_r: float, jet_d: float,
                       n: int = 41):
    """Fraction [-] of the jet intercepted by buckets ("lost jet" multiplier for wheel.py).

    Approximate model: for each streamline across the round jet the lost fraction is taken as
    max(0, (delta - delta_max(y)) / delta), i.e. linear in the pitch excess over the
    interception limit (see max_bucket_pitch_angle); streamlines are weighted by chord length
    of the circular jet. Returns 1 when z meets the criterion. Jet hitting bucket backs is
    lumped into the same loss. Accepts scalar or array U/c.
    """
    delta = 2.0 * math.pi / z
    y = np.linspace(-0.5, 0.5, n) * jet_d
    wgt = np.sqrt(np.clip(1.0 - (2.0 * y / jet_d) ** 2, 0.0, None))
    wgt /= wgt.sum()
    phi = np.arccos(np.clip((pitch_r + y) / tip_r, -1.0, 1.0))
    x = np.atleast_1d(np.asarray(U_over_c, dtype=float))[:, None]
    dmax = 2.0 * phi - 2.0 * x * (tip_r / pitch_r) * np.sin(phi)
    lost = np.clip((delta - dmax) / delta, 0.0, 1.0)
    cap = 1.0 - (lost * wgt).sum(axis=1)
    return float(cap[0]) if np.ndim(U_over_c) == 0 else cap


# ---- Pelton sizing --------------------------------------------------------------

@dataclass
class PeltonGeometry:
    """Pelton wheel / bucket dimensions [m, deg]."""
    pitch_d: float
    jet_d: float
    jet_ratio: float                 # m = D / d
    bucket_width: Range              # B, 4-5 d
    bucket_length: Range             # L, radial, 2-3 d
    bucket_depth: Range              # 0.8-1.2 d
    notch_width: Range               # lip cutout, 1.1-1.2 d
    tip_radius: float                # bucket outer (tip) radius R_a
    root_radius: float               # inner end of the bucket (rim / disc radius)
    z_tygun: float                   # 0.5 m + 15, unrounded
    U_over_c_max: float              # U/c used for the interception check
    z_min_interception: int
    z: int                           # chosen count
    pitch: float                     # bucket pitch on the pitch circle, pi D / z
    pitch_angle_deg: float
    splitter_deflection_deg: float = PELTON_SPLITTER_DEFLECTION_DEG
    splitter_axial_offset: float = 0.0   # ridge on the bucket mid-plane (B/2 from each side)
    splitter_from_tip: float = 0.0       # radial distance tip -> jet centreline on the ridge
    type: str = "pelton"

    @property
    def outer_d(self) -> float:
        return 2.0 * self.tip_radius

    @property
    def axial_width(self) -> float:
        return self.bucket_width.nom

    @property
    def pitch_r(self) -> float:
        return 0.5 * self.pitch_d

    def jet_capture(self, U_over_c):
        """Lost-jet multiplier for this wheel; pass as ``capture=geom.jet_capture`` to wheel.py."""
        return pelton_jet_capture(U_over_c, self.z, self.pitch_r, self.tip_radius, self.jet_d)


def design_pelton(
    pitch_d: float,
    jet_d: float,
    *,
    U_over_c_max: float = 0.5,
    z: int | None = None,
    tip_fraction: float = 0.5,
) -> PeltonGeometry:
    """Size a Pelton wheel for pitch diameter D [m] and jet diameter d [m].

    Rules:
    * Bucket width 4-5 d, radial length 2-3 d, depth 0.8-1.2 d (design notes; typical textbook
      proportions, cf. NPTEL ch. 7.5 and Thake, "The Micro-Hydro Pelton Turbine Manual", 2000).
    * Notch (lip cutout) width 1.1-1.2 d (rule of thumb, design brief).
    * Splitter deflection 165 deg (design notes), ridge on the bucket mid-plane.
    * Bucket radial placement: the jet centreline (pitch circle) sits ``tip_fraction`` of the
      radial length below the tip, default 0.5 = bucket centred on the jet (rule of thumb); the
      tip must clear the outer jet edge by >= 1 mm so the whole jet is cut.
    * z: Tygun (tygun_bucket_count) and the jet interception criterion
      (min_bucket_count at U_over_c_max); default z = max of the two (Tygun rounded up).
      U_over_c_max = 0.5 covers the optimum; overspeed toward runaway loses jet anyway.
    """
    r_p = 0.5 * pitch_d
    L = Range.of(jet_d, 2.0, 3.0)
    tip_ext = max(tip_fraction * L.nom, 0.5 * jet_d + 1e-3)
    tip_r = r_p + tip_ext
    zt = tygun_bucket_count(pitch_d, jet_d)
    zmin = min_bucket_count(r_p, tip_r, jet_d, U_over_c_max)
    z_sel = z if z is not None else max(int(math.ceil(zt - 1e-9)), zmin)
    return PeltonGeometry(
        pitch_d=pitch_d, jet_d=jet_d, jet_ratio=pitch_d / jet_d,
        bucket_width=Range.of(jet_d, 4.0, 5.0), bucket_length=L,
        bucket_depth=Range.of(jet_d, 0.8, 1.2), notch_width=Range.of(jet_d, 1.1, 1.2),
        tip_radius=tip_r, root_radius=tip_r - L.nom,
        z_tygun=zt, U_over_c_max=U_over_c_max, z_min_interception=zmin, z=z_sel,
        pitch=math.pi * pitch_d / z_sel, pitch_angle_deg=360.0 / z_sel,
        splitter_from_tip=tip_ext,
    )


# ---- Turgo sizing ---------------------------------------------------------------

@dataclass
class TurgoGeometry:
    """Turgo runner dimensions [m, deg]."""
    pitch_d: float
    jet_d: float
    jet_d_eff: float          # jet diameter at the runner incl. spreading
    alpha_deg: float          # jet angle to the wheel plane
    z: int
    hub_r: float
    shroud_r: float
    blade_inlet_deg: float    # from the wheel plane
    blade_exit_deg: float     # from the wheel plane
    pitch: float              # blade pitch at the pitch radius
    axial_chord: float        # = runner axial width
    zweifel: float
    shroud_thickness: float
    type: str = "turgo"

    @property
    def blade_height(self) -> float:
        return self.shroud_r - self.hub_r

    @property
    def solidity(self) -> float:
        """Axial-chord solidity b_x / s [-]."""
        return self.axial_chord / self.pitch

    @property
    def outer_d(self) -> float:
        return 2.0 * (self.shroud_r + self.shroud_thickness)

    @property
    def axial_width(self) -> float:
        return self.axial_chord

    @property
    def pitch_r(self) -> float:
        return 0.5 * self.pitch_d

    @property
    def tip_radius(self) -> float:
        return self.shroud_r


def jet_diameter_at(jet_d: float, distance: float, spread_half_angle_deg: float = 5.0) -> float:
    """Free-jet diameter [m] after ``distance`` [m]: d + 2 s tan(half angle).

    5 deg half-angle is a rule of thumb for the turbulent mixing layer of a free jet; a
    supersonic, imperfectly expanded air jet may spread differently - measure it.
    """
    return jet_d + 2.0 * distance * math.tan(math.radians(spread_half_angle_deg))


def zweifel_pitch_to_chord(beta_in_deg: float, beta_out_deg: float, zweifel: float = 0.8) -> float:
    """Pitch / axial chord s/b_x from Zweifel's loading criterion.

    Zweifel, O. (1945), "The spacing of turbo-machine blading, especially with large angular
    deflection", Brown Boveri Review 32: Z = 2 (s/b_x) cos^2(a2) (tan a1 + tan a2) ~ 0.8,
    with angles from the axial direction. Here beta is measured from the wheel plane, so
    a = 90 - beta, and inlet/outlet tangential components have opposite sign (impulse turning).
    """
    a1 = math.radians(90.0 - beta_in_deg)
    a2 = math.radians(90.0 - beta_out_deg)
    return zweifel / (2.0 * math.cos(a2) ** 2 * (math.tan(a1) + math.tan(a2)))


def design_turgo(
    pitch_d: float,
    jet_d: float,
    *,
    alpha_deg: float = 20.0,
    z: int = 22,
    blade_inlet_deg: float | None = None,
    U_over_c_design: float = 0.15,
    blade_exit_deg: float = 15.0,
    standoff: float = 0.012,
    spread_half_angle_deg: float = 5.0,
    margin_in: float | None = None,
    margin_out: float | None = None,
    zweifel: float = 0.8,
    shroud_thickness: float = 0.003,
) -> TurgoGeometry:
    """Size a Turgo runner for pitch (jet centreline) diameter D [m] and jet diameter d [m].

    Rules:
    * z = 22 (design notes: 20-24 blades for this wheel; rule of thumb).
    * Hub/shroud radii cover the spread jet (jet_diameter_at over the standoff) plus margins:
      0.5 d inside and 1.0 d outside, the extra outside because the relative flow drifts
      outward on the blade (rule of thumb).
    * Blade inlet angle: given, else beta1 at U_over_c_design (wheel.turgo_inlet_angle; use
      wheel.compromise_turgo_inlet_angle over a simulated run for a better choice). Exit
      angle 15-20 deg (design notes).
    * Axial chord from pitch via Zweifel (zweifel_pitch_to_chord), Z = 0.8.
    * Shroud ring 3 mm (rule of thumb, check with structures.py).
    """
    r_p = 0.5 * pitch_d
    d_eff = jet_diameter_at(jet_d, standoff, spread_half_angle_deg)
    mi = 0.5 * jet_d if margin_in is None else margin_in
    mo = 1.0 * jet_d if margin_out is None else margin_out
    if blade_inlet_deg is None:
        blade_inlet_deg = float(wheel_mod.turgo_inlet_angle(U_over_c_design, 1.0, alpha_deg))
    pitch = math.pi * pitch_d / z
    bx = pitch / zweifel_pitch_to_chord(blade_inlet_deg, blade_exit_deg, zweifel)
    return TurgoGeometry(
        pitch_d=pitch_d, jet_d=jet_d, jet_d_eff=d_eff, alpha_deg=alpha_deg, z=z,
        hub_r=r_p - 0.5 * d_eff - mi, shroud_r=r_p + 0.5 * d_eff + mo,
        blade_inlet_deg=blade_inlet_deg, blade_exit_deg=blade_exit_deg, pitch=pitch,
        axial_chord=bx, zweifel=zweifel, shroud_thickness=shroud_thickness,
    )


def design_from_config(cfg, **kw) -> PeltonGeometry | TurgoGeometry:
    """Size the wheel named in a DesignConfig (cfg.wheel.type, pitch_d, nozzle.design_jet_d)."""
    if cfg.wheel.type.lower() == "pelton":
        if getattr(cfg.wheel, "bucket_count", None) and "z" not in kw:
            kw["z"] = cfg.wheel.bucket_count
        return design_pelton(cfg.wheel.pitch_d, cfg.nozzle.design_jet_d, **kw)
    return design_turgo(cfg.wheel.pitch_d, cfg.nozzle.design_jet_d,
                        alpha_deg=cfg.wheel.turgo_jet_angle_deg,
                        blade_exit_deg=cfg.wheel.exit_angle_deg,
                        standoff=cfg.nozzle.standoff, **kw)


# ---- nozzle placement and splitter tolerance -------------------------------------

DEFAULT_TOLERANCES_MM = {
    # +/- mm, rule-of-thumb values for a printed wheel on bronze bushings; replace with measurements
    "splitter position on print": 0.2,
    "wheel axial runout at pitch radius": 0.3,
    "shaft end play (thrust washers)": 0.2,
    "nozzle bracket / mount": 0.3,
    "bushing clearance tilt": 0.1,
}


@dataclass
class SplitterOffset:
    """Effect of the jet centreline being an axial distance e off the splitter ridge."""
    offset: float               # e [m]
    split_major: float          # fraction of jet on the larger side [-]
    efficiency_factor: float    # approximate multiplier on wheel efficiency [-]
    side_force: float           # net axial force on the wheel [N] (0 if mdot not given)


def splitter_offset_effect(offset: float, jet_d: float, *, mdot: float = 0.0, w_rel: float = 0.0,
                           k: float = 0.5, beta_deg: float = 15.0,
                           penalty_coeff: float = 1.0) -> SplitterOffset:
    """Uneven split for an axial jet offset e [m] from the ridge.

    * Split: exact circular-segment area of a round jet cut by the ridge plane.
    * Side force: unequal exit axial momenta, mdot (f_major - f_minor) k w_rel sin(beta) [N]
      (w_rel = c - U), carried by the thrust washer.
    * Efficiency factor = 1 - penalty_coeff (e/d)^2. APPROXIMATE, rule of thumb: an ideal
      bucket turns both halves equally well, so the loss comes from the ridge being struck
      off-centre and the larger half spilling over the lip; the quadratic with coefficient
      1.0 (1 % at e = 0.1 d, ~6 % at e = 0.25 d) is a placeholder to budget tolerances, not a
      validated correlation. Test it on the rig.
    """
    R = 0.5 * jet_d
    e = min(abs(offset), R)
    seg = R * R * math.acos(e / R) - e * math.sqrt(R * R - e * e)
    f_minor = seg / (math.pi * R * R)
    f_major = 1.0 - f_minor
    force = mdot * (f_major - f_minor) * k * w_rel * math.sin(math.radians(beta_deg))
    return SplitterOffset(offset=offset, split_major=f_major,
                          efficiency_factor=max(0.0, 1.0 - penalty_coeff * (offset / jet_d) ** 2),
                          side_force=force)


@dataclass
class NozzlePlacement:
    """Where the nozzle goes [m] and how precisely (see module docstring for the frame)."""
    jet_centerline_r: float         # = pitch radius
    standoff: float                 # nozzle tip to first blade contact along the jet
    jet_free_length: float          # nozzle tip to the jet tangent / impact point
    nozzle_tip_xyz: tuple[float, float, float]
    jet_direction: tuple[float, float, float]
    jet_d_at_wheel: float
    tolerance_rss: float            # +/- m, root-sum-square of the budget
    tolerance_worst: float          # +/- m, arithmetic sum
    allowed_offset: float           # +/- m for the target efficiency penalty
    penalty_at_rss: float           # approx. efficiency loss fraction at the RSS offset
    adjust_range: float             # +/- m axial (Pelton) / radial (Turgo) adjustment to provide
    tolerances_mm: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def nozzle_placement(geom: PeltonGeometry | TurgoGeometry, *, standoff: float = 0.012,
                     tolerances_mm: dict | None = None, max_penalty: float = 0.01,
                     spread_half_angle_deg: float = 5.0) -> NozzlePlacement:
    """Nozzle position, free-jet length, and the splitter/jet alignment tolerance budget.

    Pelton: standoff is measured along the jet from the nozzle tip to where the inner jet edge
    first meets the bucket tip circle (10-15 mm per design notes). Allowed axial offset from the
    splitter is set by ``max_penalty`` through the approximate model in splitter_offset_effect.
    Turgo: standoff is along the jet to the impact point on the inlet face; the critical
    alignment is radial (jet must stay inside hub/shroud), allowed offset = smaller margin.
    Adjustment range provided = +/-(worst-case stack + 0.5 mm), rounded up to 0.5 mm
    (rule of thumb: cover the stack with room to find the optimum on the rig).
    """
    tol = dict(DEFAULT_TOLERANCES_MM if tolerances_mm is None else tolerances_mm)
    vals = np.array(list(tol.values())) * 1e-3
    rss, worst = float(np.sqrt(np.sum(vals**2))), float(np.sum(vals))
    r_p, d = geom.pitch_r, geom.jet_d
    notes: list[str] = []
    if geom.type == "pelton":
        x_entry = -math.sqrt(geom.tip_radius**2 - (r_p - 0.5 * d) ** 2)
        free = -x_entry + standoff
        tip = (-free, r_p, 0.0)
        direction = (1.0, 0.0, 0.0)
        allowed = d * math.sqrt(max_penalty / 1.0)
        pen = 1.0 - splitter_offset_effect(rss, d).efficiency_factor
        notes.append("adjust nozzle axially (along the wheel shaft) to centre the jet on the splitter")
    else:
        a = math.radians(geom.alpha_deg)
        free = standoff
        tip = (-standoff * math.cos(a), r_p, -standoff * math.sin(a))
        direction = (math.cos(a), 0.0, math.sin(a))
        allowed = min(r_p - 0.5 * geom.jet_d_eff - geom.hub_r, geom.shroud_r - r_p - 0.5 * geom.jet_d_eff)
        pen = 0.0 if rss <= allowed else float("nan")
        notes.append(f"nozzle tip is only {standoff * math.sin(a) * 1e3:.1f} mm off the inlet face "
                     "(jet at alpha): check the nozzle body clears the runner")
    d_wheel = jet_diameter_at(d, standoff, spread_half_angle_deg)
    adj = math.ceil((worst + 0.5e-3) / 0.5e-3) * 0.5e-3
    if rss > allowed:
        notes.append(f"RSS tolerance {rss * 1e3:.2f} mm exceeds allowed offset {allowed * 1e3:.2f} mm: "
                     "make the nozzle adjustable and align on the rig")
    return NozzlePlacement(
        jet_centerline_r=r_p, standoff=standoff, jet_free_length=free, nozzle_tip_xyz=tip,
        jet_direction=direction, jet_d_at_wheel=d_wheel, tolerance_rss=rss, tolerance_worst=worst,
        allowed_offset=allowed, penalty_at_rss=pen, adjust_range=adj, tolerances_mm=tol, notes=notes,
    )


# ---- envelope ---------------------------------------------------------------------

@dataclass
class WheelEnvelope:
    """Bounding cylinder of the rotor [m] for printer-bed fit and containment sizing."""
    type: str
    outer_d: float
    axial_width: float
    pitch_d: float

    def fits_bed(self, bed_x: float, bed_y: float) -> bool:
        """True if the wheel, printed flat, fits a bed of bed_x by bed_y [m]."""
        return self.outer_d <= min(bed_x, bed_y)


def wheel_envelope(geom: PeltonGeometry | TurgoGeometry) -> WheelEnvelope:
    """Outer diameter (bucket tips / Turgo shroud) and axial width (bucket width / Turgo chord).

    Excludes the hub boss and shaft; add those in the mechanical layout.
    """
    return WheelEnvelope(type=geom.type, outer_d=geom.outer_d, axial_width=geom.axial_width,
                         pitch_d=geom.pitch_d)


# ---- exhaust direction and multi-nozzle interference -------------------------------

def _p(r: float, th: float) -> np.ndarray:
    return np.array([r * math.sin(th), r * math.cos(th), 0.0])


def _t(th: float) -> np.ndarray:
    return np.array([math.cos(th), -math.sin(th), 0.0])


@dataclass
class ExhaustCheck:
    """Where the spent air goes, in the stationary frame."""
    U: float
    c: float
    c_u2: float                    # +: forward with the wheel, -: back toward the nozzle [m/s]
    c_a2: float                    # sideways / axial [m/s]
    exit_abs_angle_deg: float      # from +u toward axial; 90 = straight out sideways
    exit_azimuth_deg: float        # where the exhaust leaves the wheel (from jet tangent point)
    next_blade_clearance: float    # axial clearance at the trailing blade's back, pitch*tan(beta) [m]
    housing_hit: str               # "side wall" or "rim wall"
    housing_hit_azimuth_deg: float
    housing_hit_point: tuple[float, float, float]
    interferes_with_nozzles: list[int]
    flags: list[str]


def exhaust_check(
    U: float, c: float, geom: PeltonGeometry | TurgoGeometry, *,
    k: float = 0.5, beta_deg: float | None = None, blade_inlet_deg: float | None = None,
    nozzle_azimuths_deg: Sequence[float] = (0.0,), standoff: float = 0.012,
    nozzle_body_d: float = 0.016, nozzle_body_len: float = 0.05,
    housing_radial_gap: float = 0.015, housing_side_gap: float = 0.015,
    min_blade_clearance: float | None = None,
) -> ExhaustCheck:
    """Estimate the exhaust direction from U, c, k, beta and flag interference.

    Model: the exhaust leaves the blade with the absolute velocity of the velocity triangle
    (wheel.velocity_triangle) and travels in a straight line (no drag, entrainment or radial
    spreading - the real sheet fans out, so treat clearances as optimistic). Start point:
    Pelton - bucket lip (z = B/2) where the tip leaves the jet (azimuth phi_outer);
    Turgo - far face (z = axial chord), after the blade passage residence time.
    Checks: (1) trailing blade back: in the wheel frame the exhaust moves back one pitch while
    gaining p tan(beta) axially; flagged below ``min_blade_clearance`` (default 0.25 d, rule
    of thumb). (2) every nozzle in ``nozzle_azimuths_deg`` (jet + nozzle body, a cylinder of
    nozzle_body_d over nozzle_body_len behind the tip). (3) first housing wall hit, for an
    exhaust port / deflector position; housing is the rotor envelope plus the gaps.
    """
    typ = geom.type
    beta = beta_deg if beta_deg is not None else (15.0 if typ == "pelton" else geom.blade_exit_deg)
    kw = dict(kind=typ, k=k, beta_deg=beta)
    if typ == "turgo":
        kw.update(alpha_deg=geom.alpha_deg,
                  blade_inlet_deg=geom.blade_inlet_deg if blade_inlet_deg is None else blade_inlet_deg)
    tri = wheel_mod.velocity_triangle(U, c, **kw)
    r_p, d = geom.pitch_r, geom.jet_d
    if typ == "pelton":
        th_e = _phi(r_p, geom.tip_radius, 0.5 * d)
        z0 = 0.5 * geom.axial_width
        alpha = 0.0
        L_tip = math.sqrt(geom.tip_radius**2 - (r_p - 0.5 * d) ** 2) + standoff
    else:
        wa = max(0.5 * (tri.w_a1 + tri.w_a2), 1e-6)
        th_e = U * geom.axial_chord / wa / r_p
        z0 = geom.axial_chord
        alpha = math.radians(geom.alpha_deg)
        L_tip = standoff
    pitch = geom.pitch
    clearance = pitch * math.tan(math.radians(beta))
    min_cl = 0.25 * d if min_blade_clearance is None else min_blade_clearance
    flags: list[str] = []
    if clearance < min_cl:
        flags.append(f"exhaust may strike the trailing blade back (clearance {clearance * 1e3:.1f} mm)")

    E0 = _p(r_p, th_e) + np.array([0.0, 0.0, z0])
    v = tri.c_u2 * _t(th_e) + np.array([0.0, 0.0, tri.c_a2])
    vn = v / max(np.linalg.norm(v), 1e-12)
    # housing walls
    R_h = 0.5 * geom.outer_d + housing_radial_gap
    z_wall = z0 + housing_side_gap
    s_side = (z_wall - z0) / vn[2] if vn[2] > 1e-12 else math.inf
    vt = abs(float(np.dot(vn, _t(th_e))))
    s_rim = (math.sqrt(R_h**2 - r_p**2) / vt) if vt > 1e-12 else math.inf
    s_end = min(s_side, s_rim)
    hit = "side wall" if s_side <= s_rim else "rim wall"
    P_hit = E0 + vn * s_end
    hit_az = math.degrees(math.atan2(P_hit[0], P_hit[1]))
    if hit == "rim wall":
        flags.append(f"exhaust reaches the rim wall at azimuth {hit_az:.0f} deg before leaving sideways: "
                     "vent / deflect there so it does not re-enter the wheel")
    # nozzle / jet obstacles
    hits: list[int] = []
    s = np.linspace(0.0, s_end, 400)
    pts = E0[None, :] + s[:, None] * vn[None, :]
    for j, az in enumerate(nozzle_azimuths_deg):
        th = math.radians(az)
        P = _p(r_p, th)
        dj = math.cos(alpha) * _t(th) + np.array([0.0, 0.0, math.sin(alpha)])
        rel = pts - P
        x = rel @ dj
        perp = np.linalg.norm(rel - x[:, None] * dj[None, :], axis=1)
        radius = np.where(x > -L_tip, 0.5 * d, 0.5 * nozzle_body_d)
        on = (x <= 0.0) & (x >= -(L_tip + nozzle_body_len))
        if np.any(on & (perp < radius)):
            hits.append(j)
            flags.append(f"exhaust crosses jet / nozzle {j} at azimuth {az:.0f} deg")
    return ExhaustCheck(
        U=U, c=c, c_u2=tri.c_u2, c_a2=tri.c_a2, exit_abs_angle_deg=tri.exit_abs_angle_deg,
        exit_azimuth_deg=math.degrees(th_e), next_blade_clearance=clearance, housing_hit=hit,
        housing_hit_azimuth_deg=hit_az, housing_hit_point=tuple(float(q) for q in P_hit),
        interferes_with_nozzles=hits, flags=flags,
    )


@dataclass
class MultiNozzleCheck:
    count: int
    active_arc_deg: float          # azimuth range over which a blade is in one jet
    min_spacing_deg: float
    spacing_deg: float             # 360 / count
    ok: bool
    exhaust: list[ExhaustCheck]
    flags: list[str]


def multi_nozzle_check(geom: PeltonGeometry | TurgoGeometry, count: int, U_values: Sequence[float],
                       c: float, **exhaust_kw) -> MultiNozzleCheck:
    """Angular spacing and exhaust interference for ``count`` equally spaced nozzles.

    Minimum spacing (rule of thumb): the active arc (Pelton: from the tip first touching the
    inner jet edge to leaving the outer edge, phi_in + phi_out; Turgo: jet footprint
    d_eff / sin(alpha) plus the blade residence arc) plus one blade pitch, so no blade is
    fed by two jets at once. Exhaust is checked at each U in U_values with exhaust_check.
    """
    r_p, d = geom.pitch_r, geom.jet_d
    if geom.type == "pelton":
        arc = math.degrees(_phi(r_p, geom.tip_radius, -0.5 * d) + _phi(r_p, geom.tip_radius, 0.5 * d))
    else:
        foot = geom.jet_d_eff / math.sin(math.radians(geom.alpha_deg))
        arc = math.degrees(foot / r_p) + 2.0 * 360.0 / geom.z
    min_sp = arc + 360.0 / geom.z
    spacing = 360.0 / count
    flags: list[str] = []
    ok = count == 1 or spacing >= min_sp
    if not ok:
        flags.append(f"spacing {spacing:.0f} deg < minimum {min_sp:.0f} deg")
    az = [i * spacing for i in range(count)]
    ex = [exhaust_check(U, c, geom, nozzle_azimuths_deg=az, **exhaust_kw) for U in U_values]
    for e in ex:
        if e.interferes_with_nozzles:
            ok = False
            flags.append(f"U = {e.U:.0f} m/s: exhaust hits nozzle(s) {e.interferes_with_nozzles}")
    return MultiNozzleCheck(count=count, active_arc_deg=arc, min_spacing_deg=min_sp, spacing_deg=spacing,
                            ok=ok, exhaust=ex, flags=flags)


# ---- export ------------------------------------------------------------------------

def export_parameters(geom: PeltonGeometry | TurgoGeometry,
                      placement: NozzlePlacement | None = None) -> dict[str, float | int | str]:
    """Flat CAD parameter table: lengths in mm (``_mm``), angles in deg (``_deg``), counts."""
    out: dict[str, float | int | str] = {"type": geom.type}

    def mm(name, v):
        out[f"{name}_mm"] = round(v * 1e3, 3)

    mm("pitch_d", geom.pitch_d)
    mm("jet_d", geom.jet_d)
    mm("outer_d", geom.outer_d)
    mm("axial_width", geom.axial_width)
    out["blade_count"] = geom.z
    mm("pitch", geom.pitch)
    if isinstance(geom, PeltonGeometry):
        out["jet_ratio"] = round(geom.jet_ratio, 3)
        for n in ("bucket_width", "bucket_length", "bucket_depth", "notch_width"):
            r = getattr(geom, n)
            mm(f"{n}_min", r.min)
            mm(f"{n}_nom", r.nom)
            mm(f"{n}_max", r.max)
        mm("tip_r", geom.tip_radius)
        mm("root_r", geom.root_radius)
        mm("splitter_from_tip", geom.splitter_from_tip)
        mm("splitter_axial_offset", geom.splitter_axial_offset)
        out["splitter_deflection_deg"] = geom.splitter_deflection_deg
        out["pitch_angle_deg"] = round(geom.pitch_angle_deg, 4)
        out["z_tygun"] = round(geom.z_tygun, 2)
        out["z_min_interception"] = geom.z_min_interception
    else:
        mm("hub_r", geom.hub_r)
        mm("shroud_r", geom.shroud_r)
        mm("blade_height", geom.blade_height)
        mm("axial_chord", geom.axial_chord)
        mm("shroud_thickness", geom.shroud_thickness)
        mm("jet_d_eff", geom.jet_d_eff)
        out["jet_angle_deg"] = geom.alpha_deg
        out["blade_inlet_deg"] = round(geom.blade_inlet_deg, 3)
        out["blade_exit_deg"] = geom.blade_exit_deg
        out["solidity_axial"] = round(geom.solidity, 4)
    if placement is not None:
        mm("nozzle_standoff", placement.standoff)
        mm("jet_free_length", placement.jet_free_length)
        x, y, z = placement.nozzle_tip_xyz
        mm("nozzle_tip_x", x)
        mm("nozzle_tip_y", y)
        mm("nozzle_tip_z", z)
        mm("nozzle_adjust_range_pm", placement.adjust_range)
    return out


def _unit(name: str) -> str:
    for suf, u in (("_mm", "mm"), ("_deg", "deg")):
        if name.endswith(suf):
            return u
    return ""


def write_parameters_csv(path: str | Path, params: dict) -> Path:
    """Write ``name,value,unit`` rows (CAD-friendly, e.g. a FreeCAD/Fusion parameter import)."""
    path = Path(path)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "value", "unit"])
        for k, v in params.items():
            w.writerow([k, v, _unit(k)])
    return path


# ---- demo ----------------------------------------------------------------------------

if __name__ == "__main__":
    d, c = 0.006, 466.0
    for D in (0.200, 0.250):
        pg = design_pelton(D, d)
        tg = design_turgo(D, d)
        print(f"\n==== D = {D * 1e3:.0f} mm, d = {d * 1e3:.0f} mm ====")
        print(f"Pelton: m {pg.jet_ratio:.1f}, z_tygun {pg.z_tygun:.1f}, z_min(U/c<=0.5) {pg.z_min_interception}, "
              f"z {pg.z}, pitch {pg.pitch * 1e3:.1f} mm, tip D {pg.outer_d * 1e3:.1f} mm, width {pg.axial_width * 1e3:.1f} mm")
        print(f"  {'U/c':>5} {'z_min':>6} {'capture(z)':>11}")
        for x in (0.1, 0.21, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
            zmin = min_bucket_count(pg.pitch_r, pg.tip_radius, d, x)
            print(f"  {x:5.2f} {zmin:6d} {pg.jet_capture(x):11.3f}")
        npl = nozzle_placement(pg)
        print(f"  nozzle: free jet {npl.jet_free_length * 1e3:.1f} mm, tol RSS +/-{npl.tolerance_rss * 1e3:.2f} mm, "
              f"allowed +/-{npl.allowed_offset * 1e3:.2f} mm, adjust +/-{npl.adjust_range * 1e3:.1f} mm")
        for U in (100.0, 233.0):
            e = exhaust_check(U, c, pg)
            print(f"  exhaust U={U:.0f}: c_u2 {e.c_u2:6.1f} c_a2 {e.c_a2:6.1f} angle {e.exit_abs_angle_deg:5.1f} deg, "
                  f"hits {e.housing_hit} at {e.housing_hit_azimuth_deg:.0f} deg, blade clearance "
                  f"{e.next_blade_clearance * 1e3:.1f} mm")
        m2 = multi_nozzle_check(pg, 2, [100.0, 233.0], c)
        print(f"  2 nozzles: active arc {m2.active_arc_deg:.1f} deg, min spacing {m2.min_spacing_deg:.1f}, ok {m2.ok}")
        print(f"Turgo: z {tg.z}, hub r {tg.hub_r * 1e3:.1f}, shroud r {tg.shroud_r * 1e3:.1f}, "
              f"blade in/out {tg.blade_inlet_deg:.1f}/{tg.blade_exit_deg:.0f} deg, pitch {tg.pitch * 1e3:.1f} mm, "
              f"axial chord {tg.axial_chord * 1e3:.1f} mm, outer D {tg.outer_d * 1e3:.1f} mm")
        e = exhaust_check(100.0, c, tg)
        print(f"  exhaust U=100: c_u2 {e.c_u2:6.1f} c_a2 {e.c_a2:6.1f} angle {e.exit_abs_angle_deg:5.1f} deg, "
              f"hits {e.housing_hit}")
        for g in (pg, tg):
            env = wheel_envelope(g)
            print(f"  {g.type} envelope: D {env.outer_d * 1e3:.1f} mm x {env.axial_width * 1e3:.1f} mm, "
                  f"fits 256 mm bed: {env.fits_bed(0.256, 0.256)}")
