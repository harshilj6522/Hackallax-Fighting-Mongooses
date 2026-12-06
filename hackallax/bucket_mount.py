"""Bolt-on Pelton buckets on a laser-cut aluminum disc: root loads and joint checks.

The one-piece printed wheel is slow to print, so this module checks individually printed
buckets fastened to 1/8 in (3.175 mm) aluminum plate. Each bucket is the cup from
`cadgen.pelton_bucket` (no root block) plus a flat mounting tab that lies in the plane of the
disc. Units are SI in the functions; `MountDesign` keeps mm like the CAD modules.

Frame (same as `cadgen.pelton_bucket`): x radial outward, y tangential (jet direction, the
bucket moves toward +y), z axial. The tab is a plate in the x-y plane, `tab_t` thick in z,
centred on the splitter plane z = 0.

Layouts
-------
radial      a) two bolts in line radially ("straight down"), tab lapped on one plate face
tangential  b) two bolts side by side tangentially, one plate face
vee         c) two bolts on a line splayed back toward the trailing side (-y), one plate face
triangle    d) three bolts, two outer and one inner, one plate face
dovetail    e) dovetail root sliding into a slot cut through a stack of plates (no bolt tension)
sandwich    f) tab clamped between two plates, two bolts in line radially through all three

Loads
-----
Centrifugal F_c = m r_cg w^2 (radial) at the bucket centre of mass, jet force
F_j = mdot (c - U)(1 + k cos beta) (tangential, once per revolution) at the pitch radius.
In the plane of the tab they give direct shear plus a moment about z,
M_z = F_j (r_pitch - x_g) - F_c (y_cg - y_g), shared by the bolt group as torsional shear.
On a single plate (a to d) the shear plane is offset t_tab/2 from the tab mid-plane, so
F_c and F_j also give out-of-plane moments that pry the tab off (bolt tension) and bend
the tab. The sandwich (f) and the dovetail (e) are symmetric and have no prying.

Strength values come from `materials` (knocked-down: TDS x moisture x process). Bearing,
shear, fatigue, creep and insert pull-out factors below are typical values or guesses,
labelled where they are set. None of them is verified.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from functools import lru_cache

from . import materials as mat
from . import structures as st

MM = 1e-3
MPA = 1e6

BUCKET_MATERIALS = ("bambu_pla_basic", "bambu_pa6_cf", "bambu_ppa_cf", "hp_mjf_pa12")
DISC_MATERIALS = ("al_6061_t6", "al_5052_h32")
LAYOUTS = ("radial", "tangential", "vee", "triangle", "dovetail", "sandwich")
LAYOUT_LABEL = {
    "radial": "a) 2 bolts radial, one plate",
    "tangential": "b) 2 bolts tangential, one plate",
    "vee": "c) 2 bolts splayed back, one plate",
    "triangle": "d) 3 bolts triangle, one plate",
    "dovetail": "e) dovetail in 2-plate slot",
    "sandwich": "f) 2 bolts radial, between 2 plates",
}

#: Operating points [rpm]. Design is the 5:1 / 20 ohm case; runaway from the simulate notes.
RPM_DESIGN = 8700.0
RPM_RUNAWAY_NOMINAL = 15300.0
RPM_RUNAWAY_LOW = 19500.0

#: Status thresholds on the safety factor (strength / stress).
SF_PASS = 3.0
SF_WARN = 1.5

# ---- factors (typical values or guesses, not verified) -------------------------------
#: Bearing strength of the printed plastic as a fraction of its knocked-down tensile
#: strength (bearing at a few % hole elongation; printed plastics are a little stronger in
#: compression than tension, 1.0 keeps it simple).
PLASTIC_BEARING_FACTOR = 1.0
#: In-plane shear strength of a printed part / its tensile strength (guess, von Mises 0.58).
PLASTIC_SHEAR_FACTOR = 0.55
#: Fatigue strength at about 1e5 to 1e6 cycles / knocked-down tensile strength (guesses:
#: printed PLA fatigue is poor, nylons a little better).
FATIGUE_FACTOR = {"bambu_pla_basic": 0.25, "bambu_pa6_cf": 0.30, "bambu_ppa_cf": 0.30,
                  "hp_mjf_pa12": 0.30}
#: Sustained stress that creeps acceptably over weeks at 20 to 30 C, / knocked-down tensile
#: strength (guesses). PLA relaxes a bolt clamp within days; warm PLA (40 C+) is far worse.
CREEP_FACTOR = {"bambu_pla_basic": 0.15, "bambu_pa6_cf": 0.30, "bambu_ppa_cf": 0.35,
                "hp_mjf_pa12": 0.20}
#: Typical heat-set insert pull-out [N] in printed PLA/PA (straight knurled brass inserts,
#: hobby test data such as CNC Kitchen's; not verified, varies a lot with install heat).
INSERT_PULLOUT_N = {3.0: 800.0, 4.0: 1200.0, 5.0: 1600.0}
#: Prying multiplier on bolt tension for a flexible plastic flange (guess).
PRYING_FACTOR = 1.3

#: Bolts: ISO metric coarse tensile stress areas [mm^2] and a conservative grade.
BOLT_AS_MM2 = {3.0: 5.03, 4.0: 8.78, 5.0: 14.2}
BOLT_UTS = 400 * MPA       # property class 4.6 (the unknown bolts on hand; 8.8 is 800)
BOLT_YIELD = 240 * MPA
#: Mass of one bolt set (screw about 16 to 20 mm, nut, two washers) [kg], rough.
BOLT_SET_MASS = {3.0: 1.4e-3, 4.0: 3.0e-3, 5.0: 5.0e-3}
#: Plain washer OD [mm] (ISO 7089) and a larger "form A / fender" option.
WASHER_OD = {3.0: 7.0, 4.0: 9.0, 5.0: 10.0}
FENDER_OD = {3.0: 9.0, 4.0: 12.0, 5.0: 15.0}
#: Torque limits into plastic [N m] (common practice for M3/M4/M5 into printed parts with
#: washers; well below steel-on-steel values). Preload F = T / (0.2 d).
PLASTIC_TORQUE_NM = {3.0: 0.5, 4.0: 1.0, 5.0: 1.5}

#: Aluminum fatigue strength [Pa] at 5e8 cycles (typical handbook values).
AL_FATIGUE = {"al_6061_t6": 96.5 * MPA, "al_5052_h32": 117 * MPA}


# ---------------------------------------------------------------------------
# Jet and operating loads
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Jet:
    """Jet at the start of the run (`simulate` gives about 28 g/s and 410 m/s)."""
    mdot: float = 0.028
    c: float = 411.0
    k: float = 0.5
    beta_deg: float = 15.0

    def force(self, U: float = 0.0) -> float:
        """Peak tangential force on one bucket [N] at rim speed U (U = 0 is stalled)."""
        return st.jet_force_on_bucket(self.mdot, self.c, U, self.k, self.beta_deg)


def cycles(rpm: float = RPM_DESIGN, duration: float = 30.0, runs: int = 20) -> float:
    """Jet load cycles per bucket over the test campaign (one pass per revolution)."""
    return st.jet_cycles(rpm, duration, runs)


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class MountDesign:
    """Bolt-on bucket and disc geometry [mm]. Defaults: the recommended sandwich joint."""
    layout: str = "sandwich"
    bolt_d: float = 4.0
    tab_t: float = 6.0              # axial (z) tab thickness
    tab_top: float = 91.5           # radius where the tab meets the cup back
    disc_r: float = 89.0            # aluminum plate outer radius (cup bottom is at 91.2)
    plate_t: float = 3.175
    edge_al: float = 9.0            # outer bolt to plate edge (>= 2 d)
    edge_tab: float = 9.0           # inner bolt to tab inner end (>= 2 d in plastic)
    spacing: float = 11.0           # bolt spacing
    side_edge: float = 5.0          # bolt centre to tab side edge
    vee_deg: float = 35.0           # splay of the vee bolt line from radial
    fillet: float = 3.0             # cup-to-tab fillet radius
    neck_w: float = 7.5             # tangential width of the neck into the cup back
    y_g: float | None = None        # bolt group y; default: bucket centre of mass
    hub_r: float = 15.0             # plate inner radius (hub bore)
    n_buckets: int = 24
    pitch_r: float = 100.0
    # dovetail (layout "dovetail")
    dt_plates: int = 2              # plates in the slotted stack (root thickness = n plate_t)
    dt_neck_w: float = 7.0          # neck width at the slot mouth
    dt_head_w: float = 13.0         # dovetail head width
    dt_flank_deg: float = 45.0      # angle between flank normal and radial
    dt_depth: float = 7.0           # slot depth below the disc rim

    @property
    def n_plates(self) -> int:
        return {"sandwich": 2, "dovetail": self.dt_plates}.get(self.layout, 1)

    @property
    def symmetric(self) -> bool:
        return self.layout in ("sandwich", "dovetail")

    @property
    def root_t(self) -> float:
        """Plastic thickness carrying the joint loads [mm]."""
        return self.dt_plates * self.plate_t if self.layout == "dovetail" else self.tab_t

    def yg(self, y_cg: float = 4.0) -> float:
        return y_cg if self.y_g is None else self.y_g

    def bolts(self, y_cg: float = 4.0) -> list[tuple[float, float]]:
        """Bolt centres (x radial, y tangential) [mm]."""
        r_o = self.disc_r - self.edge_al
        y0, s = self.yg(y_cg), self.spacing
        L = self.layout
        if L in ("radial", "sandwich"):
            return [(r_o, y0), (r_o - s, y0)]
        if L == "tangential":
            return [(r_o, y0 - s / 2), (r_o, y0 + s / 2)]
        if L == "vee":
            th = math.radians(self.vee_deg)
            return [(r_o, y0 + s * math.sin(th) / 2), (r_o - s * math.cos(th), y0 - s * math.sin(th) / 2)]
        if L == "triangle":
            return [(r_o, y0 - s / 2), (r_o, y0 + s / 2), (r_o - s * math.sqrt(3) / 2, y0)]
        return []

    def tab_box(self, y_cg: float = 4.0) -> tuple[float, float, float, float]:
        """(x_lo, x_hi, y_lo, y_hi) of the tab plate [mm]."""
        if self.layout == "dovetail":
            y0 = self.yg(y_cg)
            x_lo = self.disc_r - self.dt_depth
            return x_lo, self.tab_top, y0 - self.dt_head_w / 2, y0 + self.dt_head_w / 2
        b = self.bolts(y_cg)
        ys = [p[1] for p in b]
        x_lo = min(p[0] for p in b) - self.edge_tab
        return x_lo, self.tab_top, min(ys) - self.side_edge, max(ys) + self.side_edge

    @property
    def tab_w(self) -> float:
        x_lo, x_hi, y_lo, y_hi = self.tab_box()
        return y_hi - y_lo


# ---------------------------------------------------------------------------
# Bucket mass properties (CadQuery)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BucketMass:
    """Volumes [mm^3] and centres [mm] of one bolt-on bucket (density applied later)."""
    vol_total: float
    cg_total: tuple[float, float, float]
    vol_cup: float                  # cup only (above the tab top)
    cg_cup: tuple[float, float, float]
    vol_out: float                  # part outboard of the neck top (carried by the shell)
    cg_out: tuple[float, float, float]
    shell_area: float               # cup shell section at the neck top [mm^2]
    neck_top: float                 # x of that section [mm]

    def mass(self, density: float, which: str = "total") -> float:
        v = {"total": self.vol_total, "cup": self.vol_cup, "out": self.vol_out}[which]
        return v * 1e-9 * density


def build_mounted_bucket(m: MountDesign | None = None, holes: bool = True):
    """CadQuery solid of the cup with its flat tab (mm, wheel frame). Fillets are not modelled."""
    import cadquery as cq
    from .cadgen import pelton_bucket as pb

    m = m or MountDesign()
    p = pb.BucketParams()
    cv = p.cavity
    R, t = p.pitch_r, p.wall
    a, b, c, x0, zc = cv["a"], cv["b"], cv["c"], cv["x0"], cv["zc"]
    outer = (pb._ellipsoid((R, -x0, zc), (c + t, a + t, b + t))
             .fuse(pb._ellipsoid((R, -x0, -zc), (c + t, a + t, b + t))))
    big = 200.0
    body = outer.intersect(cq.Solid.makeBox(big, big, big, cq.Vector(R - big / 2, 0, -big / 2)))
    x_lo, x_hi, y_lo, y_hi = m.tab_box()
    tz = m.root_t
    tab = cq.Solid.makeBox(x_hi - x_lo, y_hi - y_lo, tz, cq.Vector(x_lo, y_lo, -tz / 2))
    neck_hi = R - 0.3 * c
    neck = cq.Solid.makeBox(neck_hi - (x_hi - 1.0), m.neck_w, tz,
                            cq.Vector(x_hi - 1.0, 1.0, -tz / 2))
    body = body.fuse(tab).fuse(neck)
    if m.layout == "dovetail":
        # cut the flanks: head below the rim, neck of dt_neck_w through the rim
        y0 = 0.5 * (y_lo + y_hi)
        h = (m.dt_head_w - m.dt_neck_w) / 2 / math.tan(math.radians(m.dt_flank_deg))
        for sgn in (-1, 1):
            pts = [(m.disc_r - h, y0 + sgn * m.dt_head_w / 2), (m.disc_r, y0 + sgn * m.dt_neck_w / 2),
                   (m.disc_r, y0 + sgn * 20), (m.disc_r - h, y0 + sgn * 20)]
            wedge = (cq.Workplane("XY").workplane(offset=-tz / 2 - 1).polyline(pts).close()
                     .extrude(tz + 2).val())
            body = body.cut(wedge)
        # cup bottom to disc rim: keep the neck width only
        for sgn in (-1, 1):
            yb = y0 + sgn * m.dt_neck_w / 2
            box = cq.Solid.makeBox(x_hi - m.disc_r, 20, tz + 2,
                                   cq.Vector(m.disc_r, yb if sgn > 0 else yb - 20, -tz / 2 - 1))
            body = body.cut(box)
    cavity = (pb._ellipsoid((R, -x0, zc), (c, a, b)).fuse(pb._ellipsoid((R, -x0, -zc), (c, a, b))))
    body = body.cut(cavity)
    nx0 = R + (p.length / 2 - p.wall) - p.notch_depth
    body = body.cut(cq.Solid.makeBox(p.length, p.depth * 0.75, p.notch_width,
                                     cq.Vector(nx0, -1.0, -p.notch_width / 2)))
    if holes:
        for (bx, by) in m.bolts():
            body = body.cut(cq.Solid.makeCylinder(m.bolt_d / 2 + 0.2, tz + 2,
                                                  cq.Vector(bx, by, -tz / 2 - 1)))
    return body.clean()


def _vol_cg(shape) -> tuple[float, tuple[float, float, float]]:
    import cadquery as cq
    v = shape.Volume()
    if v <= 0:
        return 0.0, (0.0, 0.0, 0.0)
    cgv = cq.Shape.centerOfMass(shape)
    return v, (cgv.x, cgv.y, cgv.z)


def _halfspace(shape, x: float, above: bool = True):
    import cadquery as cq
    big = 400.0
    box = cq.Solid.makeBox(big, big, big, cq.Vector(x if above else x - big, -big / 2, -big / 2))
    return shape.intersect(box)


@lru_cache(maxsize=64)
def _mass_props_cached(m: MountDesign) -> BucketMass:
    import cadquery as cq
    from .cadgen import pelton_bucket as pb
    p = pb.BucketParams()
    # first pass at the default y_g to find the CG, then put the bolt group on it
    body = build_mounted_bucket(m)
    vt, cgt = _vol_cg(body)
    vc, cgc = _vol_cg(_halfspace(body, m.tab_top, True))
    neck_top = p.pitch_r - 0.3 * p.cavity["c"] + 0.5
    vo, cgo = _vol_cg(_halfspace(body, neck_top, True))
    slab = 0.05
    sec = _halfspace(_halfspace(body, neck_top, True), neck_top + slab, False)
    return BucketMass(vt, cgt, vc, cgc, vo, cgo, sec.Volume() / slab, neck_top)


def bucket_mass(m: MountDesign | None = None) -> BucketMass:
    """Mass properties from the CAD model, bolt group centred on the bucket's tangential CG."""
    m = m or MountDesign()
    bm = _mass_props_cached(m)
    if m.y_g is None:
        bm = _mass_props_cached(replace(m, y_g=round(bm.cg_total[1], 2)))
    return bm


def resolved(m: MountDesign) -> MountDesign:
    """The design with y_g set to the bucket centre of mass (as `bucket_mass` uses)."""
    if m.y_g is not None:
        return m
    return replace(m, y_g=round(_mass_props_cached(m).cg_total[1], 2))


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

@dataclass
class Item:
    """One check. stress and strength in the same unit; sf = strength / stress."""
    name: str
    stress: float
    strength: float
    unit: str = "MPa"
    scales: bool = True             # False: not a function of speed (creep under clamp)
    note: str = ""

    @property
    def sf(self) -> float:
        return math.inf if self.stress <= 0 else self.strength / self.stress

    @property
    def status(self) -> str:
        return "pass" if self.sf >= SF_PASS else ("warn" if self.sf >= SF_WARN else "fail")


@dataclass
class MountReport:
    design: MountDesign
    bucket_material: str
    disc_material: str
    rpm: float
    condition: str
    bucket_mass_g: float
    F_c: float
    F_j: float
    items: list[Item] = field(default_factory=list)
    bolt_shear_N: float = 0.0
    bolt_tension_N: float = 0.0

    @property
    def worst(self) -> Item:
        return min(self.items, key=lambda i: i.sf)

    @property
    def status(self) -> str:
        return self.worst.status

    def summary(self) -> str:
        d = self.design
        lines = [f"{LAYOUT_LABEL[d.layout]}, M{d.bolt_d:g}, {self.bucket_material} ({self.condition}) "
                 f"on {self.disc_material}, {self.rpm:.0f} rpm",
                 f"  bucket {self.bucket_mass_g:.2f} g, F_c {self.F_c:.0f} N, F_j {self.F_j:.1f} N, "
                 f"bolt shear {self.bolt_shear_N:.0f} N, tension {self.bolt_tension_N:.0f} N",
                 f"  {'check':40s} {'stress':>8s} {'strength':>9s} {'SF':>6s}  status"]
        for i in self.items:
            lines.append(f"  {i.name:40s} {i.stress:8.2f} {i.strength:9.1f} {i.sf:6.2f}  {i.status}"
                         + (f"  ({i.note})" if i.note else ""))
        return "\n".join(lines)


def fillet_kt(fillet_mm: float, t_mm: float) -> float:
    """Rough stress concentration at a shoulder fillet (Peterson-like fit, 1.3 to 3)."""
    if fillet_mm <= 0:
        return 3.0
    return min(3.0, max(1.3, 1.0 + 0.6 * math.sqrt(t_mm / fillet_mm)))


def _bolt_forces(m: MountDesign, F_c: float, F_j: float, cg: tuple[float, float, float],
                 y_jet: float) -> tuple[list[tuple[float, float]], list[float]]:
    """In-plane force (Fx, Fy) and tension on each bolt [N]."""
    b = m.bolts(cg[1])
    n = len(b)
    xg = sum(p[0] for p in b) / n
    yg = sum(p[1] for p in b) / n
    Mz = F_j * (m.pitch_r - xg) * MM - F_c * (cg[1] - yg) * MM          # N m, about +z
    Jp = sum(((p[0] - xg) ** 2 + (p[1] - yg) ** 2) * MM ** 2 for p in b)
    shear = []
    for (x, y) in b:
        dx, dy = (x - xg) * MM, (y - yg) * MM
        shear.append((F_c / n - Mz * dy / Jp, F_j / n + Mz * dx / Jp))
    tension = [0.0] * n
    if not m.symmetric:
        x_lo, x_hi, y_lo, y_hi = m.tab_box(cg[1])
        dz = 0.5 * m.tab_t * MM
        # F_c offset dz from the shear plane pries about y (bolts spread in x resist it),
        # F_j pries about x (bolts spread in y). Heel at the nearer tab edge (conservative).
        for M, coord, lo, hi in ((F_c * dz, 0, x_lo, x_hi), (F_j * dz, 1, y_lo, y_hi)):
            best = None
            for heel in (lo, hi):
                d = [abs(p[coord] - heel) * MM for p in b]
                s2 = sum(di * di for di in d)
                t_i = [M * di / s2 for di in d]
                if best is None or max(t_i) > max(best):
                    best = t_i
            tension = [ti + PRYING_FACTOR * bi for ti, bi in zip(tension, best)]
    return shear, tension


def check(m: MountDesign | None = None, bucket_material: str = "bambu_pa6_cf",
          rpm: float = RPM_DESIGN, disc_material: str = "al_6061_t6",
          condition: str = "conditioned", direction: str = "xy", jet: Jet | None = None,
          stalled_jet: bool = False, inserts: bool = False, sleeve: bool = False,
          torque_nm: float | None = None) -> MountReport:
    """All joint checks for one layout, bucket material and speed.

    direction "xy": tab printed flat, joint loads in the layers. "z": printed standing.
    stalled_jet: use the stalled jet force at any rpm (worst case). inserts: lap layouts
    with heat-set inserts in the tab in place of through bolts and nuts. sleeve: a metal
    tube (compression limiter, OD = d + 2 mm) through the tab, so the clamp sits on metal and
    the bolt bears on the plastic over the tube OD. torque_nm: bolt torque, default
    `PLASTIC_TORQUE_NM`; preload F = T / (0.2 d) sets the creep check under the washer.
    """
    m = resolved(m or MountDesign())
    jet = jet or Jet()
    bm = bucket_mass(m)
    pm = mat.get_material(bucket_material)
    al = mat.get_material(disc_material)
    rho = pm.density
    w = st.rpm_to_omega(rpm)
    U = w * m.pitch_r * MM
    F_j = jet.force(0.0 if stalled_jet else U)
    mass = bm.mass(rho)
    r_cg = bm.cg_total[0] * MM
    F_c = mass * r_cg * w * w
    S = mat.knocked_down_strength(pm, direction, condition)
    S_mpa = S / MPA
    tau_p = PLASTIC_SHEAR_FACTOR * S_mpa
    al_y = al.yield_strength / MPA
    al_u = al.tensile_xy / MPA
    d = m.bolt_d
    t = m.root_t
    x_lo, x_hi, y_lo, y_hi = m.tab_box(bm.cg_total[1])
    w_tab = y_hi - y_lo
    items: list[Item] = []
    rep = MountReport(m, bucket_material, disc_material, rpm, condition, mass * 1e3, F_c, F_j, items)

    # ---- cup and neck (all layouts) ----------------------------------------------------
    F_out = bm.mass(rho, "out") * bm.cg_out[0] * MM * w * w
    items.append(Item("cup shell at neck top (x Kt 2)", 2.0 * F_out / bm.shell_area, S_mpa,
                      note=f"shell {bm.shell_area:.0f} mm^2"))
    F_cup = bm.mass(rho, "cup") * bm.cg_cup[0] * MM * w * w
    A_neck = m.neck_w * t
    arm = m.pitch_r - m.tab_top
    Z_neck = t * m.neck_w ** 2 / 6.0
    kt = fillet_kt(m.fillet, m.neck_w)
    s_neck_mean = F_cup / A_neck + 0.5 * F_j * arm / Z_neck
    s_neck_alt = 0.5 * F_j * arm / Z_neck
    items.append(Item(f"cup-to-tab neck (Kt {kt:.1f}, r {m.fillet:g})",
                      kt * (s_neck_mean + s_neck_alt), S_mpa))
    Se = FATIGUE_FACTOR.get(bucket_material, 0.3) * S_mpa
    # Goodman: equivalent stress amplitude vs Se (Kt on the alternating part only)
    eq = kt * s_neck_alt / (1.0 - min(s_neck_mean / S_mpa, 0.99))
    items.append(Item("neck fatigue (Goodman, jet cycles)", eq, Se,
                      note=f"Se {FATIGUE_FACTOR.get(bucket_material, 0.3):.2f} S, {cycles(rpm):.0f} cycles"))

    if m.layout == "dovetail":
        _dovetail_items(m, rep, F_c, F_j, S_mpa, tau_p, al, bm)
        return rep

    # ---- bolted layouts ----------------------------------------------------------------
    shear, tension = _bolt_forces(m, F_c, F_j, bm.cg_total, 3.5)
    V = [math.hypot(*f) for f in shear]
    Vmax, Tmax = max(V), max(tension)
    rep.bolt_shear_N, rep.bolt_tension_N = Vmax, Tmax
    planes = 2 if m.layout == "sandwich" else 1
    As = BOLT_AS_MM2[d]
    tau_b = Vmax / planes / As
    sig_b = Tmax / As
    items.append(Item("bolt shear + tension (von Mises)", math.sqrt(sig_b ** 2 + 3 * tau_b ** 2),
                      BOLT_YIELD / MPA, note="class 4.6"))
    d_bear = d + 2.0 if sleeve else d
    items.append(Item("bearing, bolt on plastic tab" + (" (sleeve)" if sleeve else ""),
                      Vmax / (d_bear * t), PLASTIC_BEARING_FACTOR * S_mpa))
    t_al = m.plate_t
    items.append(Item(f"bearing, bolt on {t_al:.3g} mm Al", Vmax / planes / (d * t_al), 1.5 * al_y))
    # tear-out: load mostly radial; the tab tears inward (to its inner end or the next hole),
    # the aluminum outward (to the plate rim or the next hole)
    b = m.bolts(bm.cg_total[1])
    so_tab, so_al = [], []
    for i, (x, y) in enumerate(b):
        e_in = x - x_lo
        e_out = m.disc_r - x
        for j, (xj, yj) in enumerate(b):
            if j != i and abs(yj - y) < d:
                if xj < x:
                    e_in = min(e_in, x - xj - d / 2)
                else:
                    e_out = min(e_out, xj - x - d / 2)
        Fx = max(shear[i][0], 1e-9)
        so_tab.append(Fx / (2 * t * max(e_in - d / 2, 0.1)))
        so_al.append(Fx / planes / (2 * t_al * max(e_out - d / 2, 0.1)))
    items.append(Item("shear-out of plastic tab", max(so_tab), tau_p))
    items.append(Item("shear-out of Al plate edge", max(so_al), 0.6 * al_u))
    # net section at the outer bolt row: everything outboard of the row pulls on it
    x_row = max(p[0] for p in b)
    n_row = sum(1 for p in b if abs(p[0] - x_row) < 1e-6)
    w_net = w_tab - n_row * (d_bear + 0.4)
    F_row = F_cup + rho * (x_hi - x_row) * w_tab * t * 1e-9 * (0.5 * (x_hi + x_row)) * MM * w * w
    s_net = F_row / (w_net * t)
    if not m.symmetric:
        s_net += 6 * F_row * 0.5 * t / (w_net * t * t)      # lap offset bending, k = 1
    items.append(Item("tab net section at outer bolts" + ("" if m.symmetric else " + lap bending"),
                      s_net, S_mpa))
    if inserts and not m.symmetric:
        items.append(Item("heat-set insert pull-out", Tmax, INSERT_PULLOUT_N[d], unit="N",
                          note="typical values, not verified"))
    # creep under the bolt clamp (does not depend on speed); none with a metal sleeve
    if not sleeve:
        T_nm = PLASTIC_TORQUE_NM[d] if torque_nm is None else torque_nm
        P = T_nm / (0.2 * d * MM)
        A_w = math.pi / 4 * (FENDER_OD[d] ** 2 - (d + 0.4) ** 2)
        items.append(Item("clamp pressure under washer (creep)", P / A_w,
                          CREEP_FACTOR.get(bucket_material, 0.2) * S_mpa, scales=False,
                          note=f"{T_nm:g} N m, {FENDER_OD[d]:g} mm washer"))
    return rep


def _dovetail_items(m, rep, F_c, F_j, S_mpa, tau_p, al, bm):
    t = m.root_t
    phi = math.radians(m.dt_flank_deg)
    h = (m.dt_head_w - m.dt_neck_w) / 2 / math.tan(phi)          # radial height of a flank
    L_f = h / math.sin(phi)                                          # flank length
    arm = m.pitch_r - (m.disc_r - h / 2)
    N = F_c / (2 * math.cos(phi)) + F_j * arm / m.dt_head_w + 0.5 * F_j
    items = rep.items
    items.append(Item("flank bearing on plastic", N / (L_f * t), PLASTIC_BEARING_FACTOR * S_mpa))
    items.append(Item("flank bearing on Al", N / (L_f * t), 1.5 * al.yield_strength / MPA))
    items.append(Item("plastic neck tension at slot mouth", F_c / (m.dt_neck_w * t), S_mpa))
    items.append(Item("plastic head ears in shear", N * math.cos(phi) / (h * t), tau_p))
    pitch = 2 * math.pi * (m.disc_r - h) / m.n_buckets
    lug_w = pitch - m.dt_head_w
    items.append(Item("Al lug neck between slots (Kt 2)", 2.0 * F_c / (lug_w * t),
                      al.yield_strength / MPA, note=f"lug {lug_w:.1f} mm"))


def separation_rpm(m: MountDesign | None = None, bucket_material: str = "bambu_pa6_cf",
                   disc_material: str = "al_6061_t6", condition: str = "conditioned",
                   direction: str = "xy", **kw) -> tuple[float, str]:
    """Speed [rpm] where the first speed-dependent check reaches SF 1, and its name.

    Fatigue is excluded (it is a life limit, not a burst)."""
    def worst(rpm):
        r = check(m, bucket_material, rpm, disc_material, condition, direction, **kw)
        its = [i for i in r.items if i.scales and "fatigue" not in i.name]
        it = min(its, key=lambda i: i.sf)
        return it.sf, it.name
    lo, hi = 1000.0, 80000.0
    if worst(hi)[0] > 1:
        return hi, "none below 80,000 rpm"
    for _ in range(40):
        mid = math.sqrt(lo * hi)
        if worst(mid)[0] > 1:
            lo = mid
        else:
            hi = mid
    return hi, worst(hi)[1]


# ---------------------------------------------------------------------------
# Aluminum disc
# ---------------------------------------------------------------------------

def lame_rotating_annulus(r: float, a: float, b: float, rho: float, nu: float, omega: float,
                          p_out: float = 0.0) -> tuple[float, float]:
    """(sigma_r, sigma_theta) [Pa] at radius r of a spinning annular disc (inner a free,
    outer b with radial tension p_out). Plane stress, uniform thickness."""
    k = (3 + nu) / 8 * rho * omega ** 2
    sr = k * (a * a + b * b - a * a * b * b / (r * r) - r * r)
    st_ = k * (a * a + b * b + a * a * b * b / (r * r) - (1 + 3 * nu) / (3 + nu) * r * r)
    if p_out:
        c = p_out * b * b / (b * b - a * a)
        sr += c * (1 - a * a / (r * r))
        st_ += c * (1 + a * a / (r * r))
    return sr, st_


@dataclass
class DiscReport:
    disc_material: str
    rpm: float
    n_plates: int
    plate_mass_kg: float            # all plates, solid
    J_plates: float                 # kg m^2
    bolts_mass_kg: float
    J_bolts: float
    buckets_mass_kg: float
    J_buckets: float
    sigma_hole_mpa: float           # peak at a bolt hole (Kt 3) or slot root
    sigma_bore_mpa: float
    yield_mpa: float
    fatigue_mpa: float

    @property
    def J_total(self) -> float:
        return self.J_plates + self.J_bolts + self.J_buckets

    @property
    def sf_hole(self) -> float:
        return self.yield_mpa / self.sigma_hole_mpa


def check_disc(m: MountDesign | None = None, bucket_material: str = "bambu_pa6_cf",
               disc_material: str = "al_6061_t6", rpm: float = RPM_DESIGN,
               kt: float = 3.0) -> DiscReport:
    """Rotating-disc stress of the plate stack with the bucket pull as an edge load."""
    m = resolved(m or MountDesign())
    al = mat.get_material(disc_material)
    bm = bucket_mass(m)
    mb = bm.mass(mat.get_material(bucket_material).density)
    w = st.rpm_to_omega(rpm)
    a, b = m.hub_r * MM, m.disc_r * MM
    T = m.n_plates * m.plate_t * MM
    nb = len(m.bolts()) * m.n_buckets
    m_bolt = BOLT_SET_MASS[m.bolt_d] * nb
    bolts = m.bolts()
    r_bolt = (sum(p[0] for p in bolts) / len(bolts) * MM) if bolts else b
    F_rim = m.n_buckets * (mb * bm.cg_total[0] * MM * w * w + m_bolt / m.n_buckets * r_bolt * w * w)
    p_out = F_rim / (2 * math.pi * b * T)
    r_h = max(p[0] for p in bolts) * MM if bolts else b - m.dt_depth * MM
    sr, sth = lame_rotating_annulus(r_h, a, b, al.density, al.poisson, w, p_out)
    if m.layout == "dovetail":
        # lugs between slots carry the pull in the rim; root of the slot sees the hoop stress
        sig_hole = kt * sth
    else:
        sig_hole = kt * sth - sr
    _, s_bore = lame_rotating_annulus(a, a, b, al.density, al.poisson, w, p_out)
    mp = al.density * math.pi * (b * b - a * a) * T
    Jp = 0.5 * mp * (a * a + b * b)
    return DiscReport(disc_material, rpm, m.n_plates, mp, Jp, m_bolt, m_bolt * r_bolt ** 2,
                      mb * m.n_buckets, mb * m.n_buckets * (bm.cg_total[0] * MM) ** 2,
                      sig_hole / MPA, s_bore / MPA, al.yield_strength / MPA,
                      AL_FATIGUE[disc_material] / MPA)


# ---------------------------------------------------------------------------
# Projectile, balance
# ---------------------------------------------------------------------------

def bucket_projectile(mass_kg: float, r_cg: float, rpm: float) -> dict[str, float]:
    """Speed [m/s] and energy [J] of a released bucket (it leaves at its CG speed)."""
    v = st.rpm_to_omega(rpm) * r_cg
    return {"v_m_s": v, "energy_J": 0.5 * mass_kg * v * v}


def band_thickness_for_bucket(energy: float, contact_w: float = 0.018, contact_h: float = 0.010,
                              material: str = "al_6061_t6", band_r: float = 0.112,
                              band_w: float = 0.040) -> float:
    """Rough containment band thickness [m] for one bucket (larger of shear plug and stretch)."""
    al = mat.get_material(material)
    h1 = st.shear_plug_thickness(energy, 2 * (contact_w + contact_h), al.tensile_xy)
    h2 = st.band_stretch_thickness(energy, band_r, band_w, al.tensile_xy, al.elongation_xy or 10.0)
    return max(h1, h2)


def balance_allowance(rotor_mass: float, rpm: float = RPM_DESIGN, grade: float = 6.3,
                      r: float = 0.100) -> dict[str, float]:
    """ISO 1940 G-grade residual unbalance, as grams at radius r."""
    return st.iso1940_residual_unbalance(grade, rotor_mass, st.rpm_to_omega(rpm), r)


def sorted_pair_imbalance(masses_g: list[float], r: float = 0.100) -> float:
    """Residual unbalance [g at r] of buckets placed by sorting and pairing opposite.

    The heaviest goes opposite the next heaviest, and so on round the wheel; the residual is
    the vector sum. Simple heuristic, enough to show the effect of sorting.
    """
    n = len(masses_g)
    ms = sorted(masses_g, reverse=True)
    slots = [0.0] * n
    half = n // 2
    for i in range(half):
        slots[i] = ms[2 * i]
        slots[i + half] = ms[2 * i + 1]
    if n % 2:
        slots[-1] = ms[-1]
    x = sum(mi * math.cos(2 * math.pi * k / n) for k, mi in enumerate(slots))
    y = sum(mi * math.sin(2 * math.pi * k / n) for k, mi in enumerate(slots))
    return math.hypot(x, y)


def random_imbalance(masses_g: list[float]) -> float:
    """Residual unbalance [g at the bucket radius] of buckets in the given order."""
    n = len(masses_g)
    x = sum(mi * math.cos(2 * math.pi * k / n) for k, mi in enumerate(masses_g))
    y = sum(mi * math.sin(2 * math.pi * k / n) for k, mi in enumerate(masses_g))
    return math.hypot(x, y)


# ---------------------------------------------------------------------------
# Tables for the doc
# ---------------------------------------------------------------------------

def default_designs() -> dict[str, MountDesign]:
    """One design per layout with the same bolt and tab sizes (M4, 6 mm tab)."""
    return {L: MountDesign(layout=L) for L in LAYOUTS}


def layout_table(bucket_material: str = "bambu_pa6_cf", rpm: float = RPM_DESIGN,
                 disc_material: str = "al_6061_t6", condition: str = "conditioned",
                 **kw) -> list[dict]:
    """One row per layout. kw go to `check` (e.g. sleeve=True, torque_nm=0.3)."""
    rows = []
    for L, m in default_designs().items():
        r = check(m, bucket_material, rpm, disc_material, condition, **kw)
        n_sep, why = separation_rpm(m, bucket_material, disc_material, condition, **kw)
        rows.append(dict(layout=L, label=LAYOUT_LABEL[L], mass_g=r.bucket_mass_g,
                         tab_w=resolved(m).tab_w, shear=r.bolt_shear_N, tension=r.bolt_tension_N,
                         worst=r.worst.name, sf=r.worst.sf, status=r.status,
                         sep_rpm=n_sep, sep_mode=why))
    return rows


def main() -> None:  # pragma: no cover
    jet = Jet()
    print(f"jet force: stalled {jet.force():.1f} N, at {RPM_DESIGN:.0f} rpm "
          f"{jet.force(st.rpm_to_omega(RPM_DESIGN) * 0.1):.1f} N; "
          f"{cycles():.0f} cycles over 20 runs of 30 s")
    for bmat in BUCKET_MATERIALS:
        print(f"\n== {bmat} ==")
        for row in layout_table(bmat, torque_nm=0.3):
            print(f"  {row['label']:38s} {row['mass_g']:5.2f} g  V {row['shear']:5.0f} N  "
                  f"T {row['tension']:5.0f} N  worst {row['worst']:38s} SF {row['sf']:5.2f} "
                  f"{row['status']:4s}  separates {row['sep_rpm']:6.0f} rpm ({row['sep_mode']})")
    print()
    for bmat in ("bambu_pla_basic", "bambu_pa6_cf"):
        for rpm in (RPM_DESIGN, RPM_RUNAWAY_NOMINAL, RPM_RUNAWAY_LOW):
            print(check(MountDesign(), bmat, rpm, sleeve=True).summary())
    for dm in DISC_MATERIALS:
        for rpm in (RPM_DESIGN, RPM_RUNAWAY_LOW):
            d = check_disc(MountDesign(), "bambu_pa6_cf", dm, rpm)
            print(f"disc {dm} {rpm:.0f} rpm: hole peak {d.sigma_hole_mpa:.1f} MPa "
                  f"(SF {d.sf_hole:.1f}), plates {d.plate_mass_kg * 1e3:.0f} g, "
                  f"J total {d.J_total * 1e3:.2f} g m^2")


if __name__ == "__main__":  # pragma: no cover
    main()
