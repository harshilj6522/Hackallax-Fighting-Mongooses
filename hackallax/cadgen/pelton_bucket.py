"""Parametric Pelton bucket: STEP export and a dimensioned drawing.

Needs CadQuery (`pip install cadquery`). Units are mm in this module (CAD convention).

Geometry
--------
Each half-cup cavity is an ellipsoid whose centre sits in front of the opening plane, so the
plane cuts it before its equator. That sets the lip exit angle: the cavity wall leaves the
opening plane at `exit_angle_deg` from the jet direction, which is the 15 deg of a 165 deg
bucket. The two cavities meet at the opening plane on the bucket centre line, forming the
splitter ridge with an included angle of 2 x exit angle. The outer shell is the same pair of
ellipsoids grown by the wall thickness. A notch is cut in the outer lip so the jet can reach
the splitter of the next bucket without striking this one, and a root block ties the cup into
the rim ring.

Coordinates for a single bucket (also the wheel frame at bucket angle 0):
    X  radial, outward. X = 0 is the wheel axis; the cup centre sits at the pitch radius.
    Y  tangential, the jet direction. The opening plane is Y = 0, the cup lies at Y > 0.
    Z  axial (along the shaft). The splitter lies on Z = 0.
The wheel turns about Z, counter-clockwise seen from +Z.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from pathlib import Path

import numpy as np

try:
    import cadquery as cq
except ImportError as e:  # pragma: no cover
    raise ImportError("hackallax.cadgen needs CadQuery: pip install cadquery") from e


@dataclass
class BucketParams:
    """Bucket dimensions in mm (and degrees). Defaults are the recommended design."""
    jet_d: float = 7.0              # design jet diameter (4.0 mm throat, 7 mm at the bucket)
    width: float = 28.0             # B, axial, outside (4.0 d: low end of 4-5 d, less windage)
    length: float = 17.5            # L, radial, outside (2.5 d)
    depth: float = 7.0              # cavity depth from the opening plane (1.0 d)
    wall: float = 2.0               # shell thickness (SLS PA12 / FDM nylon)
    exit_angle_deg: float = 15.0    # lip angle from the jet direction (165 deg bucket)
    notch_width: float = 8.0        # 1.15 d
    notch_depth: float = 2.5        # radial, below the inner lip at the tip (rule of thumb)
    root_width: float = 18.0        # axial width of the root block
    root_thickness: float = 6.0     # tangential thickness of the root block
    root_y: float = 7.0             # tangential position of the root block centre
    pitch_d: float = 200.0          # wheel pitch diameter (jet centre line)
    n_buckets: int = 24
    rim_outer_r: float | None = None  # default: just inside the cup bottom
    rim_inner_r: float | None = None
    rim_width: float = 22.0         # axial width of the rim ring (pair model)

    # ---- derived ------------------------------------------------------------------
    @property
    def pitch_r(self) -> float:
        return 0.5 * self.pitch_d

    @property
    def cavity(self) -> dict:
        """Ellipsoid parameters of one half-cup cavity, solved from the lip-angle condition.

        u = x0/a, where x0 is how far in front of the opening plane the centre sits and a is
        the tangential semi-axis. Lip slope gives u/(1+u) = 4 D tan(exit) / B_in.
        """
        B_in = self.width - 2 * self.wall
        L_in = self.length - 2 * self.wall
        k = 4 * self.depth * math.tan(math.radians(self.exit_angle_deg)) / B_in
        if k >= 1:
            raise ValueError("cup too deep for this width and exit angle")
        u = k / (1 - k)
        a = self.depth / (1 - u)                 # tangential (Y)
        s = math.sqrt(1 - u * u)
        b = (B_in / 4) / s                       # axial (Z) for each half-cup
        c = (L_in / 2) / s                       # radial (X)
        return dict(u=u, a=a, b=b, c=c, x0=u * a, zc=B_in / 4)

    @property
    def tip_r(self) -> float:
        return self.pitch_r + self.length / 2

    @property
    def root_r(self) -> float:
        return self.pitch_r - self.length / 2

    @property
    def pitch(self) -> float:
        return math.pi * self.pitch_d / self.n_buckets

    @property
    def rim_r(self) -> tuple[float, float]:
        cv = self.cavity
        outer = self.rim_outer_r or (self.pitch_r - cv["c"] - self.wall + 0.5)
        inner = self.rim_inner_r or (outer - 6.0)
        return inner, outer


def t_wall(p: "BucketParams") -> float:
    return p.wall


def _ellipsoid(center, axes) -> "cq.Solid":
    """Ellipsoid with semi-axes (ax, ay, az) along X, Y, Z."""
    m = cq.Matrix([[axes[0], 0, 0, center[0]],
                   [0, axes[1], 0, center[1]],
                   [0, 0, axes[2], center[2]]])
    return cq.Solid.makeSphere(1.0, angleDegrees1=-90, angleDegrees2=90).transformGeometry(m)


def build_bucket(p: BucketParams | None = None, root: bool = True) -> "cq.Solid":
    """One bucket at wheel angle 0, cup centre at (pitch_r, 0, 0)."""
    p = p or BucketParams()
    cv = p.cavity
    a, b, c, x0, zc = cv["a"], cv["b"], cv["c"], cv["x0"], cv["zc"]
    t = p.wall
    R = p.pitch_r
    outer = (_ellipsoid((R, -x0, zc), (c + t, a + t, b + t))
             .fuse(_ellipsoid((R, -x0, -zc), (c + t, a + t, b + t))))
    big = 4 * (p.length + p.width + p.depth)
    behind = cq.Solid.makeBox(big, big, big, cq.Vector(R - big / 2, 0, -big / 2))
    body = outer.intersect(behind)
    if root:
        # fuse the root before cutting the cup, so the cavity is one clean surface
        r_in, r_out = p.rim_r
        x_lo = r_out - 2.0                       # overlap into the rim ring
        x_hi = R - 0.3 * c                       # well into the cup back
        blk = cq.Solid.makeBox(x_hi - x_lo, p.root_thickness, p.root_width,
                               cq.Vector(x_lo, p.root_y - p.root_thickness / 2, -p.root_width / 2))
        body = body.fuse(blk)
    cavity = (_ellipsoid((R, -x0, zc), (c, a, b))
              .fuse(_ellipsoid((R, -x0, -zc), (c, a, b))))
    body = body.cut(cavity)
    # notch in the lip at the tip, through the front of the cup
    nx0 = R + (p.length / 2 - p.wall) - p.notch_depth
    notch = cq.Solid.makeBox(p.length, p.depth * 0.75, p.notch_width,
                             cq.Vector(nx0, -1.0, -p.notch_width / 2))
    body = body.cut(notch)
    return body.clean()


def build_pair(p: BucketParams | None = None) -> "cq.Shape":
    """Two adjacent buckets on a rim-ring segment, spaced at the wheel pitch angle."""
    p = p or BucketParams()
    b0 = build_bucket(p)
    ang = 360.0 / p.n_buckets
    b1 = b0.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), ang)
    r_in, r_out = p.rim_r
    span = ang * 2.2
    ring = (cq.Workplane("XY").workplane(offset=-p.rim_width / 2)
            .circle(r_out).circle(r_in).extrude(p.rim_width).val())
    wedge = (cq.Workplane("XY").workplane(offset=-p.rim_width)
             .polyline([(0, 0),
                        (2 * r_out * math.cos(math.radians(-0.6 * ang)), 2 * r_out * math.sin(math.radians(-0.6 * ang))),
                        (2 * r_out * math.cos(math.radians(ang * 0.5)), 2 * r_out * math.sin(math.radians(ang * 0.5))),
                        (2 * r_out * math.cos(math.radians(-0.6 * ang + span)), 2 * r_out * math.sin(math.radians(-0.6 * ang + span)))])
             .close().extrude(2 * p.rim_width).val())
    seg = ring.intersect(wedge)
    return seg.fuse(b0).fuse(b1).clean()


def build_wheel_ring(p: BucketParams | None = None) -> "cq.Shape":
    """All buckets on a full rim ring (no disc or hub: those depend on the hub design)."""
    p = p or BucketParams()
    b0 = build_bucket(p)
    r_in, r_out = p.rim_r
    shape = (cq.Workplane("XY").workplane(offset=-p.rim_width / 2)
             .circle(r_out).circle(r_in).extrude(p.rim_width).val())
    for i in range(p.n_buckets):
        shape = shape.fuse(b0.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), i * 360.0 / p.n_buckets))
    return shape.clean()


def mass_g(shape, density_kg_m3: float = 1010.0) -> float:
    """Mass in grams (shape in mm)."""
    return shape.Volume() * 1e-9 * density_kg_m3 * 1e3


def export_step(shape, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cq.exporters.export(cq.Workplane().add(shape), str(path))
    return path


# ---- drawing ------------------------------------------------------------------------

def _hlr_lines(shape, view_dir, x_dir, n=40):
    """Visible and hidden edges projected onto a view plane, as lists of (N, 2) arrays."""
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopoDS import TopoDS

    hlr = HLRBRep_Algo()
    hlr.Add(shape.wrapped)
    hlr.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(), gp_Dir(*view_dir), gp_Dir(*x_dir))))
    hlr.Update()
    hlr.Hide()
    h = HLRBRep_HLRToShape(hlr)

    def lines(compounds):
        out = []
        for comp in compounds:
            if comp.IsNull():
                continue
            ex = TopExp_Explorer(comp, TopAbs_EDGE)
            while ex.More():
                crv = BRepAdaptor_Curve(TopoDS.Edge_s(ex.Current()))
                ts = np.linspace(crv.FirstParameter(), crv.LastParameter(), n)
                pts = np.array([[crv.Value(t).X(), crv.Value(t).Y()] for t in ts])
                out.append(pts)
                ex.Next()
        return out

    vis = lines([h.VCompound(), h.Rg1LineVCompound(), h.OutLineVCompound()])
    hid = lines([h.HCompound(), h.OutLineHCompound()])
    return vis, hid


def _section_lines(shape, plane_origin, plane_normal, u_dir, n=60):
    """Section of the solid by a plane, as polylines in plane coordinates (u, v)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from OCP.gp import gp_Pln, gp_Pnt, gp_Dir
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopoDS import TopoDS

    sec = BRepAlgoAPI_Section(shape.wrapped, gp_Pln(gp_Pnt(*plane_origin), gp_Dir(*plane_normal)))
    sec.Build()
    u = np.array(u_dir, float)
    nrm = np.array(plane_normal, float)
    v = np.cross(nrm, u)
    o = np.array(plane_origin, float)
    out = []
    ex = TopExp_Explorer(sec.Shape(), TopAbs_EDGE)
    while ex.More():
        crv = BRepAdaptor_Curve(TopoDS.Edge_s(ex.Current()))
        ts = np.linspace(crv.FirstParameter(), crv.LastParameter(), n)
        P = np.array([[crv.Value(t).X(), crv.Value(t).Y(), crv.Value(t).Z()] for t in ts]) - o
        out.append(np.c_[P @ u, P @ v])
        ex.Next()
    return out


def _dim(ax, p0, p1, offset, text, side=1, fs=8):
    """Linear dimension between p0 and p1, drawn offset perpendicular to the line."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0
    nrm = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-12) * side
    q0, q1 = p0 + nrm * offset, p1 + nrm * offset
    for p, q in ((p0, q0), (p1, q1)):
        ax.plot([p[0], q[0] + nrm[0] * 1.0], [p[1], q[1] + nrm[1] * 1.0], lw=0.5, color="0.35")
    ax.annotate("", xy=q1, xytext=q0, arrowprops=dict(arrowstyle="<|-|>", lw=0.6, color="0.15",
                                                       shrinkA=0, shrinkB=0, mutation_scale=7))
    m = 0.5 * (q0 + q1) + nrm * 1.2
    ang = math.degrees(math.atan2(d[1], d[0]))
    if ang > 90 or ang < -90:
        ang += 180
    ax.text(m[0], m[1], text, ha="center", va="center", rotation=ang, fontsize=fs,
            bbox=dict(fc="white", ec="none", pad=0.4))


def _plot(ax, vis, hid=(), lw=1.0):
    for l in hid:
        ax.plot(l[:, 0], l[:, 1], lw=0.5, color="0.55", ls=(0, (3, 2)))
    for l in vis:
        ax.plot(l[:, 0], l[:, 1], lw=lw, color="k")
    ax.set_aspect("equal")
    ax.axis("off")


def drawing(p: BucketParams | None = None, path: str | Path = "pelton_bucket_drawing.png",
            density_kg_m3: float = 1010.0, material: str = "SLS PA12") -> Path:
    """Three views plus a mid-plane section and an isometric, with dimensions and a title block."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection

    p = p or BucketParams()
    cv = p.cavity
    bucket = build_bucket(p)
    R = p.pitch_r
    m = mass_g(bucket, density_kg_m3)

    fig = plt.figure(figsize=(16.5, 11.0))
    fig.patch.set_facecolor("white")
    gs = fig.add_gridspec(2, 3, left=0.03, right=0.97, top=0.93, bottom=0.17, wspace=0.12, hspace=0.18)
    fig.suptitle("Pelton bucket, recommended design (dimensions in mm)", fontsize=15, x=0.03, ha="left")

    # Front view: looking into the cup along +Y (the jet direction). Horizontal = Z, vertical = X.
    ax = fig.add_subplot(gs[0, 0])
    # Hidden-line removal is unreliable where the root block meets the shell, so draw the cup
    # by HLR and the root block by hand: solid where it shows below the lip, dashed behind it.
    vis, hid = _hlr_lines(build_bucket(p, root=False), (0, 1, 0), (0, 0, 1))
    _plot(ax, vis, hid)
    r_in, r_out = p.rim_r
    x_lo, x_hi = r_out - 2.0, R - 0.3 * cv["c"]
    zr = p.root_width / 2
    ao, bo, co = cv["a"] + t_wall(p), cv["b"] + t_wall(p), cv["c"] + t_wall(p)
    rem = 1 - (cv["x0"] / ao) ** 2 - ((zr - cv["zc"]) / bo) ** 2
    x_cover = R - co * math.sqrt(max(rem, 0.0))       # lip outline at the root's side faces
    for zz in (-zr, zr):
        ax.plot([zz, zz], [x_lo, x_cover], color="k", lw=1.0)
        ax.plot([zz, zz], [x_cover, x_hi], color="0.55", lw=0.5, ls=(0, (3, 2)))
    ax.plot([-zr, zr], [x_lo, x_lo], color="k", lw=1.0)
    ax.plot([-zr, zr], [x_hi, x_hi], color="0.55", lw=0.5, ls=(0, (3, 2)))
    _dim(ax, (-zr, x_lo), (zr, x_lo), -3, f"root {p.root_width:.1f}", fs=7)
    ax.set_title("Front view (looking along the jet)", fontsize=10)
    W, L, t = p.width, p.length, p.wall
    _dim(ax, (-W / 2, R + L / 2), (W / 2, R + L / 2), 4, f"B = {W:.1f}")
    _dim(ax, (W / 2, R - L / 2), (W / 2, R + L / 2), 4, f"L = {L:.1f}", side=-1)
    nz = p.notch_width / 2
    _dim(ax, (-nz, R + L / 2 - t - p.notch_depth), (nz, R + L / 2 - t - p.notch_depth), -3.0,
         f"notch {p.notch_width:.1f}")
    _dim(ax, (-nz, R + L / 2 - t - p.notch_depth), (-nz, R + L / 2), 9,
         f"notch depth {t + p.notch_depth:.1f}", side=1, fs=7)
    ax.axhline(R, color="tab:blue", lw=0.6, ls="-.")
    ax.text(W / 2 + 9, R, "jet centre line\n(pitch radius)", fontsize=7, color="tab:blue", va="center")
    ax.plot([0, 0], [R - L / 2 - 6, R + L / 2 + 2], color="tab:red", lw=0.5, ls="-.")
    ax.text(0.6, R - L / 2 - 6, "splitter", fontsize=7, color="tab:red")

    # Section A-A: plane X = pitch radius, through the jet. Horizontal = Y (jet), vertical = Z.
    ax = fig.add_subplot(gs[0, 1])
    sec = _section_lines(bucket, (R, 0, 0), (1, 0, 0), (0, 1, 0))
    _plot(ax, sec, lw=1.3)
    ax.set_title("Section A-A at the jet centre line (pitch radius)", fontsize=10)
    yd = p.depth
    _dim(ax, (0, 0), (yd, 0), -W / 2 - 3, f"depth {yd:.1f}", side=1)
    ax.annotate("", xy=(0, 0), xytext=(-10, 0), arrowprops=dict(arrowstyle="-|>", color="tab:blue", lw=1.2))
    ax.text(-10, 1.0, "jet", color="tab:blue", fontsize=8)
    # lip exit direction
    zl = W / 2 - t
    ang = math.radians(p.exit_angle_deg)
    for s in (1, -1):
        ax.plot([0, -8 * math.cos(ang)], [s * zl, s * (zl + 8 * math.sin(ang))], color="tab:green", lw=0.8)
    ax.text(-9.5, zl - 3.0, f"exit {p.exit_angle_deg:.0f} deg\n(165 deg bucket)", fontsize=7, color="tab:green", ha="center")
    ax.text(1.5, -2.2, f"splitter {2 * p.exit_angle_deg:.0f} deg", fontsize=7, color="tab:red", va="center")
    _dim(ax, (yd + t, -W / 2), (yd + t, W / 2), 5, f"B = {W:.1f}", side=-1)

    # Side view: looking along -Z (axial). Horizontal = Y (jet), vertical = X (radial).
    ax = fig.add_subplot(gs[0, 2])
    vis, hid = _hlr_lines(bucket, (0, 0, -1), (0, 1, 0))
    _plot(ax, vis, hid)
    ax.set_title("Side view (looking along the shaft)", fontsize=10)
    r_in, r_out = p.rim_r
    y0 = p.root_y - p.root_thickness / 2
    _dim(ax, (y0, r_out - 2), (y0 + p.root_thickness, r_out - 2), -3, f"root {p.root_thickness:.1f}")
    _dim(ax, (0, r_in), (p.depth + t, r_in), -4, f"{p.depth + t:.1f} overall", fs=7)
    _dim(ax, (p.depth + t + 2, p.root_r), (p.depth + t + 2, p.tip_r), 3, f"L = {L:.1f}", side=-1, fs=7)
    ax.axhline(r_out, color="0.5", lw=0.6, ls="--")
    ax.text(-9, r_out - 1.5, f"rim r = {r_out:.1f}", fontsize=7, color="0.3")
    ax.axhline(R, color="tab:blue", lw=0.6, ls="-.")
    ax.text(-9, R + 0.4, f"pitch r = {R:.1f}", fontsize=7, color="tab:blue")
    ax.axhline(p.tip_r, color="0.5", lw=0.6, ls="--")
    ax.text(-9, p.tip_r + 0.4, f"tip r = {p.tip_r:.2f}", fontsize=7, color="0.3")

    # Section B-B: plane Z = cup centre (one half-cup), horizontal = Y, vertical = X
    ax = fig.add_subplot(gs[1, 0])
    sec = _section_lines(bucket, (0, 0, cv["zc"]), (0, 0, -1), (0, 1, 0))
    _plot(ax, sec, lw=1.3)
    ax.set_title(f"Section B-B through one half-cup (Z = {cv['zc']:.1f})", fontsize=10)
    _dim(ax, (p.depth + t, R - L / 2 + t), (p.depth + t, R + L / 2 - t), 4,
         f"inner {L - 2 * t:.1f}", side=-1, fs=7)
    _dim(ax, (0, R - L / 2 - 0.5), (t, R - L / 2 - 0.5), -2.5, f"wall {t:.1f}", fs=7)

    # Isometric (shaded tessellation)
    ax = fig.add_subplot(gs[1, 1])
    verts, tris = bucket.tessellate(0.02, 0.08)
    V = np.array([[v.x, v.y, v.z] for v in verts])
    T = np.array(tris)
    view = np.array([-0.55, -0.75, 0.45])
    view /= np.linalg.norm(view)
    up = np.array([1.0, 0, 0])
    xr = np.cross(up, view)
    xr /= np.linalg.norm(xr)
    yr = np.cross(view, xr)
    Pv = (V - V.mean(0)) @ np.c_[xr, yr, view]
    tri3 = V[T]
    nrm = np.cross(tri3[:, 1] - tri3[:, 0], tri3[:, 2] - tri3[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
    light = np.array([-0.3, -0.8, 0.6])
    light /= np.linalg.norm(light)
    shade = 0.35 + 0.6 * np.abs(nrm @ light)
    order = np.argsort(Pv[T][:, :, 2].mean(1))
    polys = Pv[T][order][:, :, :2]
    cols = np.c_[shade[order], shade[order], shade[order] * 1.02].clip(0, 1)
    ax.add_collection(PolyCollection(polys, facecolors=cols, edgecolors="none"))
    ax.set_xlim(Pv[:, 0].min() - 2, Pv[:, 0].max() + 2)
    ax.set_ylim(Pv[:, 1].min() - 2, Pv[:, 1].max() + 2)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Isometric", fontsize=10)

    # Two-bucket spacing sketch: side view of the pair
    ax = fig.add_subplot(gs[1, 2])
    pair = build_pair(p)
    vis, _ = _hlr_lines(pair, (0, 0, 1), (1, 0, 0))
    _plot(ax, vis, lw=0.8)
    ax.set_title(f"Two buckets on the rim ({p.n_buckets} buckets, {360 / p.n_buckets:.1f} deg apart)", fontsize=10)
    ang = math.radians(360 / p.n_buckets)
    p0 = (R, 0.0)
    p1 = (R * math.cos(ang), R * math.sin(ang))
    _dim(ax, p0, p1, 14, f"pitch {p.pitch:.1f}", side=1, fs=8)

    # title block
    info = [
        ("Jet d (design)", f"{p.jet_d:.1f}  (4.0 mm throat, ~7.1 mm at 12 mm standoff)"),
        ("B / L / depth", f"{p.width:.1f} / {p.length:.1f} / {p.depth:.1f}   = {p.width / p.jet_d:.1f} d / {p.length / p.jet_d:.1f} d / {p.depth / p.jet_d:.1f} d"),
        ("Wall, notch", f"{p.wall:.1f};  notch {p.notch_width:.1f} wide x {p.notch_depth:.1f} deep"),
        ("Exit angle, splitter", f"{p.exit_angle_deg:.0f} deg (165 deg bucket);  splitter included {2 * p.exit_angle_deg:.0f} deg"),
        ("Wheel", f"pitch D {p.pitch_d:.0f}, {p.n_buckets} buckets, pitch {p.pitch:.1f}, tip D {2 * p.tip_r:.1f}"),
        ("Cavity ellipsoids", f"{cv['c']:.2f} x {cv['a']:.2f} x {cv['b']:.2f} (radial, jet, axial); Z +/-{cv['zc']:.2f}, {cv['x0']:.2f} ahead of opening"),
        ("Mass", f"{m:.2f} g each in {material} ({density_kg_m3:.0f} kg/m^3), root included"),
    ]
    tb = fig.add_axes([0.03, 0.02, 0.94, 0.12])
    tb.axis("off")
    for i, (k, v) in enumerate(info):
        col, row = divmod(i, 4)
        tb.text(0.008 + col * 0.5, 0.88 - row * 0.25, f"{k}:", fontsize=9, weight="bold", transform=tb.transAxes)
        tb.text(0.15 + col * 0.5, 0.88 - row * 0.25, v, fontsize=9, transform=tb.transAxes)
    tb.add_patch(plt.Rectangle((0, -0.08), 1, 1.12, fill=False, transform=tb.transAxes, lw=1))
    tb.text(0.995, 0.0, "hackallax.cadgen.pelton_bucket", fontsize=7, ha="right", transform=tb.transAxes, color="0.4")

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def main(out_dir: str | Path = "cad/archive/one-piece-bucket") -> dict:
    p = BucketParams()
    out = Path(out_dir)
    bucket = build_bucket(p)
    pair = build_pair(p)
    files = {
        "bucket": export_step(bucket, out / "pelton_bucket.step"),
        "pair": export_step(pair, out / "pelton_bucket_pair.step"),
        "drawing": drawing(p, out / "pelton_bucket_drawing.png"),
    }
    print(f"bucket mass {mass_g(bucket):.2f} g (PA12), cavity {p.cavity}")
    for k, v in files.items():
        print(k, v)
    return files


if __name__ == "__main__":
    main()
