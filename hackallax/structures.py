"""Rotor structural checks for the impulse wheel: disc, rim ring, buckets, hub, balance, runaway.

All inputs and outputs are SI (m, kg, s, Pa, J) unless a name says otherwise.

Models are first-pass hand calcs (plane-stress rotating discs, thin rings, cantilever bucket
roots). They are meant to show which part governs and by how much, not to replace a test
spin behind a guard. Two simplifications make them conservative:
  - the rim ring check assumes the ring alone carries all bucket centrifugal load, and
  - the disc check assumes the disc alone carries it (as a radial pull at its outer edge).
In reality the two share it.

Key result from the design notes: rim hoop stress depends only on rim speed, sigma = rho U^2,
so a bigger wheel does not help at a given U. The operating point sets U (U/c ~ 0.2-0.5).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import materials as mat
from .materials import Material, Printer, get_material, get_printer

G0 = 9.80665


def rpm_to_omega(rpm: float) -> float:
    return rpm * math.pi / 30.0


def omega_to_rpm(omega: float) -> float:
    return omega * 30.0 / math.pi


# ---------------------------------------------------------------------------
# Rotating disc and ring stresses (plane stress)
# ---------------------------------------------------------------------------

def solid_disc_center_stress(rho: float, nu: float, U: float) -> float:
    """Peak stress [Pa] at the center of a solid uniform disc, sigma_r = sigma_t = (3+nu)/8 rho U^2.

    U is the speed of the disc's outer edge [m/s].
    """
    return (3.0 + nu) / 8.0 * rho * U * U


def bored_disc_hoop_stress(rho: float, nu: float, omega: float, a: float, b: float) -> float:
    """Hoop stress at the bore [Pa] of a disc with a central hole (inner radius a, outer b [m]).

    sigma_t(a) = (3+nu)/4 rho w^2 [b^2 + (1-nu)/(3+nu) a^2]. A small hole doubles the
    solid-disc center stress.
    """
    return (3.0 + nu) / 4.0 * rho * omega ** 2 * (b * b + (1.0 - nu) / (3.0 + nu) * a * a)


def thin_rim_stress(rho: float, U: float) -> float:
    """Hoop stress in a thin free-spinning ring [Pa], sigma = rho U^2."""
    return rho * U * U


def edge_load_hoop_at_bore(p_edge: float, a: float, b: float) -> float:
    """Hoop stress at the bore [Pa] from a uniform radial pull p_edge [Pa] on the outer edge.

    Lame thick cylinder: sigma_t(a) = 2 p b^2 / (b^2 - a^2). For a solid disc (a = 0)
    the stress is uniform and equal to p_edge.
    """
    if a <= 0.0:
        return p_edge
    return 2.0 * p_edge * b * b / (b * b - a * a)


def rim_speed_factor(shape: str, nu: float = 0.35, a_over_b: float = 0.0) -> float:
    """Factor K in sigma_max = K rho U^2 for "rim", "solid" disc, or "bored" disc."""
    if shape == "rim":
        return 1.0
    if shape == "solid":
        return (3.0 + nu) / 8.0
    if shape == "bored":
        return (3.0 + nu) / 4.0 * (1.0 + (1.0 - nu) / (3.0 + nu) * a_over_b ** 2)
    raise ValueError("shape must be 'rim', 'solid' or 'bored'")


def max_rim_speed(sigma_allow: float, rho: float, shape: str = "rim", nu: float = 0.35,
                  a_over_b: float = 0.0) -> float:
    """Rim speed [m/s] at which the peak stress reaches sigma_allow: U = sqrt(sigma / (K rho))."""
    return math.sqrt(sigma_allow / (rim_speed_factor(shape, nu, a_over_b) * rho))


def rpm_for_rim_speed(U: float, diameter: float) -> float:
    """Shaft speed [rpm] giving rim speed U [m/s] at the given diameter [m]."""
    return omega_to_rpm(2.0 * U / diameter)


def ring_hoop_stress(rho: float, ring_area: float, ring_r: float, omega: float,
                     n_buckets: int = 0, bucket_mass: float = 0.0, bucket_r: float | None = None) -> float:
    """Hoop stress [Pa] in a rim ring that also carries the buckets as dead load.

    sigma = rho U_ring^2 + n m r_b w^2 / (2 pi A), equivalent to rho_eff U_ring^2 with
    rho_eff = rho + n m r_b / (2 pi A R^2). ring_area is the ring cross-section [m^2],
    ring_r its mean radius [m]. Assumes the ring alone holds the buckets (conservative).
    """
    r_b = ring_r if bucket_r is None else bucket_r
    U = omega * ring_r
    return rho * U * U + n_buckets * bucket_mass * r_b * omega ** 2 / (2.0 * math.pi * ring_area)


def ring_effective_density(rho: float, ring_area: float, ring_r: float, n_buckets: int,
                           bucket_mass: float, bucket_r: float | None = None) -> float:
    """rho_eff [kg/m^3] such that ring hoop stress = rho_eff U_ring^2."""
    r_b = ring_r if bucket_r is None else bucket_r
    return rho + n_buckets * bucket_mass * r_b / (2.0 * math.pi * ring_area * ring_r ** 2)


# ---------------------------------------------------------------------------
# Buckets
# ---------------------------------------------------------------------------

def centrifugal_force(mass: float, radius: float, omega: float) -> float:
    """F = m r w^2 [N]."""
    return mass * radius * omega ** 2


def jet_force_on_bucket(mdot: float, c: float, U: float = 0.0, k: float = 0.5,
                        beta_deg: float = 15.0) -> float:
    """Peak tangential jet force on one bucket [N]: mdot (c - U)(1 + k cos beta).

    Worst case is U = 0 (stalled wheel, full jet on one bucket). With the wheel running
    the jet is shared across buckets, but each bucket sees close to this as it passes
    through the jet. beta is the exit angle from full reversal (15 deg for a 165 deg bucket).
    """
    return mdot * max(c - U, 0.0) * (1.0 + k * math.cos(math.radians(beta_deg)))


def bucket_root_stress(F_centrifugal: float, F_jet: float, arm: float, width: float,
                       thickness: float) -> tuple[float, float]:
    """(tension [Pa], bending [Pa]) at a rectangular bucket root.

    width is the root dimension along the axle [m], thickness along the tangent [m].
    The jet force acts tangentially at `arm` [m] from the root and bends the root about
    the axle direction: sigma_b = 6 F arm / (width thickness^2).
    """
    A = width * thickness
    return F_centrifugal / A, 6.0 * F_jet * arm / (width * thickness ** 2)


def jet_cycles(rpm: float, duration: float, runs: int = 1) -> float:
    """Load cycles per bucket: one jet pass per revolution."""
    return rpm / 60.0 * duration * runs


# ---------------------------------------------------------------------------
# Geometry, mass and inertia
# ---------------------------------------------------------------------------

@dataclass
class RotorDesign:
    """Simple axisymmetric rotor: printed disc + rim ring + buckets on a metal hub.

    Defaults follow the design notes: 200 mm pitch, 6 mm jet, ~30 buckets of ~2 g.
    Lengths in m, masses in kg.
    """

    pitch_d: float = 0.200            # jet centerline diameter
    outer_d: float = 0.224            # overall wheel diameter including bucket tips
    bore_d: float = 0.030             # wheel bore = hub OD
    disc_thickness: float = 0.006
    disc_outer_r: float = 0.086       # disc ends where the rim ring starts
    ring_inner_r: float = 0.086
    ring_outer_r: float = 0.094
    ring_width: float = 0.014         # axial width of the rim ring
    n_buckets: int = 30
    bucket_mass: float = 0.002
    bucket_r: float | None = None     # bucket center of mass radius, default pitch radius
    bucket_width: float = 0.027       # bucket axial width (4.5 jet diameters)
    root_width: float = 0.020         # bucket root, axial
    root_thickness: float = 0.005     # bucket root, tangential
    jet_arm: float = 0.010            # root to jet centerline, radial
    hub_od: float = 0.030
    hub_id: float = 0.008             # shaft
    hub_length: float = 0.025
    hub_density: float = 2700.0       # 6061 hub
    bolt_n: int = 4
    bolt_d: float = 0.004
    bolt_circle_r: float = 0.022
    press_fit_interference: float = 0.0  # diametral [m], 0 if bolted only
    generator_inertia: float = 0.0    # armature J [kg m^2], at the generator shaft
    belt_ratio: float = 4.0           # wheel rpm / generator rpm

    @property
    def r_bucket(self) -> float:
        return self.pitch_d / 2.0 if self.bucket_r is None else self.bucket_r

    @property
    def ring_area(self) -> float:
        return (self.ring_outer_r - self.ring_inner_r) * self.ring_width

    @property
    def ring_r(self) -> float:
        return 0.5 * (self.ring_inner_r + self.ring_outer_r)

    @classmethod
    def from_config(cls, cfg, **overrides) -> "RotorDesign":
        """Build from a hackallax.config.DesignConfig (pitch diameter, belt ratio, bucket count and
        width when set), rest default."""
        kw = dict(pitch_d=cfg.wheel.pitch_d, belt_ratio=cfg.wheel.belt_ratio)
        if getattr(cfg.wheel, "bucket_count", None):
            kw["n_buckets"] = cfg.wheel.bucket_count
        if getattr(cfg.wheel, "bucket_width", None):
            kw["bucket_width"] = cfg.wheel.bucket_width
        scale = cfg.wheel.pitch_d / 0.200
        if abs(scale - 1.0) > 1e-9:
            kw.update(outer_d=0.224 * scale, disc_outer_r=0.086 * scale,
                      ring_inner_r=0.086 * scale, ring_outer_r=0.094 * scale)
        kw.update(overrides)
        return cls(**kw)


def _annulus(rho: float, r_in: float, r_out: float, t: float) -> tuple[float, float]:
    m = rho * math.pi * (r_out ** 2 - r_in ** 2) * t
    return m, 0.5 * m * (r_out ** 2 + r_in ** 2)


@dataclass
class MassProperties:
    """Masses [kg] and polar inertias [kg m^2] at the wheel shaft."""

    disc_mass: float
    ring_mass: float
    buckets_mass: float
    hub_mass: float
    J_disc: float
    J_ring: float
    J_buckets: float
    J_hub: float
    J_generator_reflected: float

    @property
    def wheel_mass(self) -> float:
        return self.disc_mass + self.ring_mass + self.buckets_mass + self.hub_mass

    @property
    def J_wheel(self) -> float:
        return self.J_disc + self.J_ring + self.J_buckets + self.J_hub

    @property
    def J_total(self) -> float:
        return self.J_wheel + self.J_generator_reflected


def mass_properties(design: RotorDesign, material: str | Material) -> MassProperties:
    """Mass and polar inertia; buckets as point masses at r_bucket.

    Generator armature inertia is reflected to the wheel shaft as J_gen / belt_ratio^2
    (the generator turns belt_ratio times slower than the wheel).
    """
    m = get_material(material)
    d = design
    md, Jd = _annulus(m.density, d.bore_d / 2, d.disc_outer_r, d.disc_thickness)
    mr, Jr = _annulus(m.density, d.ring_inner_r, d.ring_outer_r, d.ring_width)
    mb = d.n_buckets * d.bucket_mass
    Jb = mb * d.r_bucket ** 2
    mh, Jh = _annulus(d.hub_density, d.hub_id / 2, d.hub_od / 2, d.hub_length)
    Jg = d.generator_inertia / d.belt_ratio ** 2
    return MassProperties(md, mr, mb, mh, Jd, Jr, Jb, Jh, Jg)


def kinetic_energy(J: float, omega: float) -> float:
    """0.5 J w^2 [J]."""
    return 0.5 * J * omega ** 2


# ---------------------------------------------------------------------------
# Balance
# ---------------------------------------------------------------------------

def imbalance_force(mass: float, radius: float, omega: float) -> float:
    """Rotating force [N] from an unbalance mass [kg] at radius [m]."""
    return mass * radius * omega ** 2


def iso1940_residual_unbalance(G_mm_s: float, rotor_mass: float, omega: float,
                               correction_r: float) -> dict[str, float]:
    """Permissible residual unbalance per ISO 1940-1 (now ISO 21940-11) style G grades.

    e_per = G / w (G in mm/s -> e in mm). U_per = e_per M. Returns
    e_per_um [micrometre], U_per_gmm [g mm], mass_at_r_g [g at correction_r], force_N.
    Single-plane: for a thin wheel the whole allowance goes in one plane.
    """
    e_mm = G_mm_s / omega
    U_gmm = e_mm * rotor_mass * 1e3
    return {
        "e_per_um": e_mm * 1e3,
        "U_per_gmm": U_gmm,
        "mass_at_r_g": U_gmm / (correction_r * 1e3),
        "force_N": rotor_mass * e_mm * 1e-3 * omega ** 2,
    }


# ---------------------------------------------------------------------------
# Runaway and containment (rough)
# ---------------------------------------------------------------------------

def shear_plug_thickness(energy: float, perimeter: float, uts: float) -> float:
    """Rough plate thickness [m] to stop a blunt fragment by shear plugging.

    Work to push a plug of the given contact perimeter [m] through thickness h, with the
    shear force tau P h falling linearly to zero over a displacement h: W = tau P h^2 / 2,
    tau = 0.6 UTS. Solved for h. This is a rough rule, not a validated penetration formula.
    """
    tau = 0.6 * uts
    return math.sqrt(2.0 * energy / (tau * perimeter))


def band_stretch_thickness(energy: float, radius: float, width: float, uts: float,
                           elongation_pct: float, participation: float = 0.25) -> float:
    """Rough band thickness [m] so a containment ring absorbs `energy` by stretching.

    Plastic work capacity ~ UTS * strain_at_break * participation * band volume
    (2 pi R w h). participation = 0.25 assumes only a quarter of the band yields
    (fragments hit locally). Rough rule.
    """
    eps = elongation_pct / 100.0
    return energy / (uts * eps * participation * 2.0 * math.pi * radius * width)


CONTAINMENT_MATERIALS = ("steel_1018", "al_6061_t6", "pc_sheet")


def containment_estimate(energy_total: float, design: RotorDesign, n_fragments: int = 3,
                         clearance: float = 0.015,
                         materials_: tuple[str, ...] = CONTAINMENT_MATERIALS) -> dict[str, dict[str, float]]:
    """Rough containment band thickness per material [m].

    Assumptions (conservative, rough): the wheel bursts into n_fragments (3 is the usual
    turbine-disc assumption); each fragment carries energy_total / n_fragments, all of it
    treated as translational (no energy spent crushing the plastic fragment); it hits with a
    contact patch of bucket width x (ring thickness + 10 mm). Thickness is the larger of the
    shear-plug and band-stretch estimates. Treat it as a starting point, not a rating.
    """
    E_frag = energy_total / n_fragments
    perimeter = 2.0 * (design.bucket_width + (design.ring_outer_r - design.ring_inner_r) + 0.010)
    R = design.outer_d / 2.0 + clearance
    out = {}
    for key in materials_:
        m = get_material(key)
        h1 = shear_plug_thickness(E_frag, perimeter, m.tensile_xy)
        h2 = band_stretch_thickness(energy_total, R, max(design.ring_width * 2, 0.03),
                                    m.tensile_xy, m.elongation_xy or 10.0)
        out[key] = {"shear_plug_m": h1, "band_stretch_m": h2, "recommended_m": max(h1, h2)}
    return out


# ---------------------------------------------------------------------------
# Printer bed fit
# ---------------------------------------------------------------------------

@dataclass
class BedFit:
    fits: bool
    margin: float       # m, smallest bed dimension minus wheel diameter
    fraction: float     # wheel diameter / smallest bed dimension
    warn: bool          # above 90 % of bed: nylon warps at the corners/edges
    message: str


def bed_fit(outer_d: float, printer: str | Printer, warn_fraction: float = 0.90) -> BedFit:
    """Can a wheel of outer_d [m] be printed flat on this printer?"""
    p = get_printer(printer)
    bed = min(p.build_x, p.build_y)
    frac = outer_d / bed
    fits = outer_d <= bed
    warn = frac > warn_fraction
    if not fits:
        msg = f"does not fit: {outer_d * 1e3:.0f} mm wheel on {bed * 1e3:.0f} mm bed ({p.name})"
    elif warn:
        msg = (f"fits with {(bed - outer_d) * 1e3:.0f} mm to spare but uses {frac:.0%} of the bed; "
               "nylon/CF tends to lift near the bed edges")
    else:
        msg = f"fits, {(bed - outer_d) * 1e3:.0f} mm margin ({frac:.0%} of the {bed * 1e3:.0f} mm bed)"
    return BedFit(fits, bed - outer_d, frac, warn, msg)


# ---------------------------------------------------------------------------
# Hub joint
# ---------------------------------------------------------------------------

def bolt_loads(torque: float, n_bolts: int, bolt_circle_r: float, bolt_d: float,
               plate_t: float) -> tuple[float, float, float]:
    """(force per bolt [N], bolt shear [Pa], bearing stress in the plastic [Pa]).

    Torque [N m] shared equally by n bolts on radius bolt_circle_r; bearing on the
    projected area bolt_d x plate_t of the printed disc. Ignores clamp friction (conservative).
    """
    F = torque / (n_bolts * bolt_circle_r)
    return F, F / (math.pi * bolt_d ** 2 / 4.0), F / (bolt_d * plate_t)


def bore_growth(hoop_stress_at_bore: float, bore_r: float, E: float) -> float:
    """Radial growth [m] of a bore with free (zero radial stress) surface: u = sigma_t r / E."""
    return hoop_stress_at_bore * bore_r / E


def solid_shaft_growth(rho: float, nu: float, E: float, omega: float, r: float) -> float:
    """Radial growth [m] at the surface of a solid spinning cylinder/disc: (1-nu) rho w^2 r^3 / (4 E)."""
    return (1.0 - nu) * rho * omega ** 2 * r ** 3 / (4.0 * E)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

@dataclass
class Check:
    """One check. value and allowable in the same unit; status pass/warn/fail/info.

    pass: value <= allowable (allowable includes the safety factor).
    warn: above allowable but below the knocked-down strength (no safety factor).
    fail: above the knocked-down strength.
    """

    name: str
    value: float
    allowable: float | None
    unit: str
    status: str
    note: str = ""

    @property
    def margin(self) -> float | None:
        """allowable / value - 1 (positive is good)."""
        if self.allowable is None or self.value == 0:
            return None
        return self.allowable / self.value - 1.0


def _status(value: float, allowable: float, strength: float) -> str:
    if value <= allowable:
        return "pass"
    return "warn" if value <= strength else "fail"


@dataclass
class JetLoad:
    """Jet conditions for bucket loads. Defaults: design notes at the start of the run."""

    mdot: float = 0.030        # kg/s
    c: float = 466.0           # m/s, jet speed
    k: float = 0.5
    beta_deg: float = 15.0


@dataclass
class StructuralReport:
    material: str
    rpm: float
    rim_speed: float
    safety_factor: float
    condition: str
    checks: list[Check] = field(default_factory=list)
    info: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def worst(self) -> str:
        order = {"info": 0, "pass": 1, "warn": 2, "fail": 3}
        return max((c.status for c in self.checks), key=order.__getitem__, default="pass")

    def summary(self) -> str:
        lines = [
            f"Rotor check: {self.material}, {self.rpm:.0f} rpm, pitch rim speed {self.rim_speed:.0f} m/s, "
            f"SF {self.safety_factor:g}, {self.condition}",
            f"{'check':42s} {'value':>10s} {'allow':>10s} {'unit':6s} {'margin':>7s}  status",
        ]
        for c in self.checks:
            allow = f"{c.allowable:10.3g}" if c.allowable is not None else f"{'':>10s}"
            margin = f"{c.margin:+7.0%}" if c.margin is not None else f"{'':>7s}"
            lines.append(f"{c.name:42s} {c.value:10.3g} {allow} {c.unit:6s} {margin}  {c.status}"
                         + (f"  ({c.note})" if c.note else ""))
        lines.append(f"Overall: {self.worst.upper()}")
        for k, v in self.info.items():
            lines.append(f"  {k}: {v:.4g}")
        lines.extend(f"  note: {n}" for n in self.notes)
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.summary()


def check_rotor(design: RotorDesign, material: str | Material, rpm: float,
                jet: JetLoad | None = None, safety_factor: float = mat.DEFAULT_SAFETY_FACTOR,
                condition: str = "conditioned", printer: str | Printer | None = "bambu_x1c",
                runaway_rim_speed: float | None = None, balance_grade: float = 6.3,
                test_runs: int = 20, run_duration: float = 30.0) -> StructuralReport:
    """Run all rotor checks at `rpm` and return a report with pass/warn/fail per item.

    Stresses use in-plane (XY) strength: the wheel is printed flat, so hoop, radial and
    bucket-root stresses lie in the layers. runaway_rim_speed defaults to 0.8 c.
    """
    m = get_material(material)
    jet = jet or JetLoad()
    d = design
    w = rpm_to_omega(rpm)
    U = w * d.pitch_d / 2.0
    allow = mat.design_allowable(m, "xy", condition, safety_factor)
    strength = mat.knocked_down_strength(m, "xy", condition)
    E = m.modulus("xy", condition)
    rep = StructuralReport(m.key, rpm, U, safety_factor, condition)
    MPa = 1e6

    def stress(name: str, s: float, note: str = "") -> None:
        rep.checks.append(Check(name, s / MPa, allow / MPa, "MPa", _status(s, allow, strength), note))

    # Disc: rotation + bucket/ring pull at its outer edge.
    F_bucket = centrifugal_force(d.bucket_mass, d.r_bucket, w)
    F_ring = mass_properties(d, m).ring_mass * d.ring_r * w * w
    p_edge = (d.n_buckets * F_bucket + F_ring) / (2 * math.pi * d.disc_outer_r * d.disc_thickness)
    a, b = d.bore_d / 2, d.disc_outer_r
    s_rot = bored_disc_hoop_stress(m.density, m.poisson, w, a, b) if a > 0 else \
        solid_disc_center_stress(m.density, m.poisson, w * b)
    s_edge = edge_load_hoop_at_bore(p_edge, a, b)
    stress("disc hoop at bore (rotation + rim pull)", s_rot + s_edge,
           f"rotation {s_rot / MPa:.1f} + rim/buckets {s_edge / MPa:.1f}")

    # Rim ring with buckets hanging on it.
    s_ring = ring_hoop_stress(m.density, d.ring_area, d.ring_r, w, d.n_buckets, d.bucket_mass, d.r_bucket)
    rho_eff = ring_effective_density(m.density, d.ring_area, d.ring_r, d.n_buckets, d.bucket_mass, d.r_bucket)
    stress("rim ring hoop (ring carries buckets)", s_ring, f"rho_eff {rho_eff:.0f} kg/m3")
    stress("bare thin rim at pitch, rho U^2", thin_rim_stress(m.density, U), "reference only")
    rep.checks[-1].status = "info"

    # Bucket root.
    F_jet = jet_force_on_bucket(jet.mdot, jet.c, 0.0, jet.k, jet.beta_deg)
    s_t, s_b = bucket_root_stress(F_bucket, F_jet, d.jet_arm, d.root_width, d.root_thickness)
    stress("bucket root tension + jet bending", s_t + s_b,
           f"pull {F_bucket:.0f} N, jet {F_jet:.1f} N (stalled)")

    # Fatigue: alternating stress is the jet bending, once per rev.
    # Rough rule: keep the alternating stress under 30 % of the part strength for 1e4-1e5 cycles.
    cycles = jet_cycles(rpm, run_duration, test_runs)
    fat_limit = 0.30 * strength
    rep.checks.append(Check("bucket root alternating (jet) stress", s_b / MPa, fat_limit / MPa, "MPa",
                            "pass" if s_b <= fat_limit else "warn",
                            f"{cycles:.0f} cycles in {test_runs} runs; limit 30% of part strength, rough rule"))

    # Hub bolts and press fit.
    T_peak = F_jet * d.pitch_d / 2.0
    F_bolt, tau_bolt, s_bear = bolt_loads(T_peak, d.bolt_n, d.bolt_circle_r, d.bolt_d, d.disc_thickness)
    stress("bolt bearing in printed disc", s_bear, f"{F_bolt:.0f} N per bolt at stall torque {T_peak:.2f} N m")
    u_bore = bore_growth(s_rot + s_edge, a, E) if a > 0 else 0.0
    u_hub = solid_shaft_growth(d.hub_density, 0.33, 69e9, w, d.hub_od / 2)
    loosen = 2 * (u_bore - u_hub)
    if d.press_fit_interference > 0:
        st = "pass" if loosen < 0.5 * d.press_fit_interference else ("warn" if loosen < d.press_fit_interference else "fail")
        rep.checks.append(Check("press fit: diametral loosening", loosen * 1e6,
                                d.press_fit_interference * 1e6, "um", st, "bore grows, hub barely does"))
    else:
        rep.checks.append(Check("bore diametral growth vs hub", loosen * 1e6, None, "um", "info",
                                "a press fit needs more interference than this, plus creep allowance"))

    # Bed fit.
    if printer is not None:
        bf = bed_fit(d.outer_d, printer)
        st = "fail" if not bf.fits else ("warn" if bf.warn and m.process == "fdm" else "pass")
        rep.checks.append(Check(f"bed fit ({get_printer(printer).key})", d.outer_d * 1e3,
                                (d.outer_d + bf.margin) * 1e3, "mm", st, bf.message))

    # Mass, inertia, energy, balance.
    mp = mass_properties(d, m)
    rep.info["wheel mass [kg]"] = mp.wheel_mass
    rep.info["J wheel [kg m2]"] = mp.J_wheel
    rep.info["J generator reflected [kg m2]"] = mp.J_generator_reflected
    rep.info["KE at this speed [J]"] = kinetic_energy(mp.J_total, w)
    bal = iso1940_residual_unbalance(balance_grade, mp.wheel_mass, w, d.outer_d / 2)
    rep.info[f"G{balance_grade:g} allowed unbalance at rim [g]"] = bal["mass_at_r_g"]
    rep.info["force from 0.5 g at rim [N]"] = imbalance_force(0.5e-3, d.outer_d / 2, w)
    rep.info["jet cycles per bucket per run"] = jet_cycles(rpm, run_duration)

    # Runaway: ring governs. Burst when ring stress reaches knocked-down strength.
    U_run = runaway_rim_speed if runaway_rim_speed is not None else 0.8 * jet.c
    w_run = 2 * U_run / d.pitch_d
    s_run = ring_hoop_stress(m.density, d.ring_area, d.ring_r, w_run, d.n_buckets, d.bucket_mass, d.r_bucket)
    rep.checks.append(Check(f"runaway ring stress at U={U_run:.0f} m/s", s_run / MPa, strength / MPa, "MPa",
                            "pass" if s_run <= strength else "fail",
                            "vs part strength, no SF; fail means it bursts before runaway"))
    w_burst = w * math.sqrt(strength / s_ring)
    w_end = min(w_burst, w_run)
    E_burst = kinetic_energy(mp.J_wheel, w_end)
    rep.info["burst speed estimate [rpm]"] = omega_to_rpm(w_burst)
    rep.info["energy released at burst or runaway [J]"] = E_burst
    for k, v in containment_estimate(E_burst, d).items():
        rep.info[f"containment {k} rough thickness [mm]"] = v["recommended_m"] * 1e3

    rep.notes += [
        "Ring and disc checks each assume that part alone carries the buckets (conservative).",
        f"Allowable = XY strength x moisture ({condition}) x process {mat.PROCESS_KNOCKDOWN[m.process]} / SF.",
        "Jet bending uses the stalled-wheel force; it is small next to the centrifugal pull.",
        "Containment numbers are rough energy rules; spin-test behind a guard first.",
    ]
    if not m.verified:
        rep.notes.append(f"{m.key} values are not verified against the TDS (evidence: {m.evidence}).")
    if mp.J_generator_reflected == 0.0:
        rep.notes.append("Generator armature inertia not given; spin-up energy is the wheel only.")
    return rep


if __name__ == "__main__":
    from .materials import list_materials

    design = RotorDesign(press_fit_interference=0.10e-3)
    print(check_rotor(design, "bambu_paht_cf", 10_000))
    print()
    # Notes check: PA12 at U = 100 m/s.
    print(f"PA12 solid disc center at 100 m/s: {solid_disc_center_stress(1010, 0.4, 100) / 1e6:.2f} MPa, "
          f"thin rim: {thin_rim_stress(1010, 100) / 1e6:.2f} MPa")
    print(f"2 g bucket at 100 mm, 10,000 rpm: {centrifugal_force(0.002, 0.1, rpm_to_omega(10_000)):.0f} N")
    print("\nAllowable bare-rim speed, conditioned, SF 3 (and rpm at 200 mm):")
    for k in list_materials():
        mm = get_material(k)
        if mm.process == "metal":
            continue
        U = max_rim_speed(mat.design_allowable(mm, condition="conditioned"), mm.density)
        print(f"  {k:16s} {U:5.0f} m/s  {rpm_for_rim_speed(U, 0.2):6.0f} rpm")
