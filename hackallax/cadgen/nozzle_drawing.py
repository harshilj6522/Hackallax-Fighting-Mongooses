"""Nozzle layout drawing and nozzle STEP.

Produces `cad/nozzle/nozzle.step` (revolved nozzle body from `nozzle_layout.build_step`) and
`cad/nozzle/nozzle_layout.png`: the nozzle on the wheel seen along the shaft, the nozzle section
with its dimensions, a rough meridional section of the wheel through the jet, and a title
block.

    python -m hackallax.cadgen.nozzle_drawing

Units are mm in this module. Wheel coordinates follow `hackallax.nozzle_layout`: X radial,
Y along the jet (bucket square to the jet at Y = 0), Z axial. The main view is drawn with Y
horizontal and X vertical so the jet runs left to right.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .. import gas, nozzle, supply
from ..config import DesignConfig, load_config
from .. import nozzle_layout as nl
from .pelton_bucket import BucketParams, _dim, _hlr_lines, _plot, _section_lines, build_bucket

MM = 1e3
CL = dict(color="tab:blue", lw=0.6, ls="-.")              # centre lines
HID = dict(color="0.55", lw=0.6, ls=(0, (3, 2)))           # hidden / projected lines
SEC = dict(facecolor="0.85", edgecolor="k", lw=1.0, hatch="////")
LBL = dict(fontsize=7.5, color="0.1")

# Schematic quick-connect hardware (typical 1/4 in industrial plug and coupler), mm
QD = dict(thread_len=10.0, thread_d=13.7, plug_bore=8.0, hex_len=8.0, hex_flats=14.3,
          hex_corners=16.5, nose_len=6.0, nose_d=9.5, min_bore=5.0, coupler_len=34.0,
          coupler_d=24.0, sleeve_len=12.0, hose_len=22.0, hose_d=13.0)

# Rough hub stack (mm): 608 bearings, 1/8 in aluminum plates, printed disc
HUB = dict(shaft_d=8.0, brg_d=22.0, brg_w=7.0, brg_inner_d=12.1, plate_t=3.175, shoulder_hole=19.0,
           plate_r=35.0, disc_t=6.0, disc_hole_r=12.0, bolt_r=25.0, bolt_d=4.0, collar_d=16.0,
           collar_w=7.0, shroud_gap=1.5, shroud_t=3.0)


# ---- helpers ------------------------------------------------------------------------

def _half_section(lay: nl.NozzleLayout) -> np.ndarray:
    """Closed half-section of the nozzle body as (u, r) in mm (u upstream from the exit)."""
    inner, outer = lay.profile()
    return np.array(inner + outer) * MM


def _draw_nozzle(ax, lay: nl.NozzleLayout, x0: float, y0: float, zorder=3):
    """Nozzle body in section (both halves hatched), exit plane at plot x = x0, axis at y = y0."""
    from matplotlib.patches import Polygon

    hs = _half_section(lay)
    for s in (1, -1):
        ax.add_patch(Polygon(np.c_[x0 - hs[:, 0], y0 + s * hs[:, 1]], closed=True, zorder=zorder, **SEC))


def _draw_qd(ax, lay: nl.NozzleLayout, x_mouth: float, y0: float, labels=True):
    """Schematic quick-connect plug threaded into the port, coupler and hose stub upstream.

    Plot x decreases going upstream (the jet runs +x). Returns key x positions.
    """
    from matplotlib.patches import Polygon, Rectangle

    q = QD
    xt = x_mouth + q["thread_len"]           # thread end inside the port
    r_t, r_b = q["thread_d"] / 2, q["plug_bore"] / 2
    r_tap = lay.port["tap_drill"] / 2 * MM
    # male thread (section, opposite hatch), zig-zag crests into the port wall
    for s in (1, -1):
        ax.add_patch(Polygon([(xt, y0 + s * r_b), (x_mouth, y0 + s * r_b), (x_mouth, y0 + s * r_t),
                              (xt, y0 + s * r_tap)], closed=True, fc="0.93", ec="k", lw=0.8,
                             hatch="\\\\\\\\", zorder=4))
        n = 9
        xs = np.linspace(xt, x_mouth, 2 * n + 1)
        rr = np.where(np.arange(2 * n + 1) % 2 == 0, r_tap - 0.6, np.linspace(r_tap, r_t, 2 * n + 1))
        ax.plot(xs, y0 + s * rr, color="k", lw=0.5, zorder=5)
    # hex (outline, across corners with the flat edges)
    xh0, xh1 = x_mouth, x_mouth - q["hex_len"]
    ax.add_patch(Rectangle((xh1, y0 - q["hex_corners"] / 2), q["hex_len"], q["hex_corners"],
                           fc="white", ec="k", lw=1.0, zorder=4))
    for s in (1, -1):
        ax.plot([xh1, xh0], [y0 + s * q["hex_flats"] / 2] * 2, color="k", lw=0.5, zorder=5)
    # nose (plug body into the coupler)
    xn1 = xh1 - q["nose_len"]
    ax.add_patch(Rectangle((xn1, y0 - q["nose_d"] / 2), q["nose_len"], q["nose_d"], fc="white", ec="k",
                           lw=1.0, zorder=4))
    # coupler with its sleeve
    xc1 = xn1 - q["coupler_len"]
    ax.add_patch(Rectangle((xc1, y0 - q["coupler_d"] / 2), q["coupler_len"], q["coupler_d"], fc="white",
                           ec="k", lw=1.0, zorder=4))
    xs0 = xn1 - 2.0
    for xx in (xs0, xs0 - q["sleeve_len"]):
        ax.plot([xx, xx], [y0 - q["coupler_d"] / 2, y0 + q["coupler_d"] / 2], color="k", lw=0.5, zorder=5)
    # hose stub with a break line
    xe = xc1 - q["hose_len"]
    rh = q["hose_d"] / 2
    ax.plot([xc1, xe], [y0 + rh] * 2, color="k", lw=1.0, zorder=4)
    ax.plot([xc1, xe], [y0 - rh] * 2, color="k", lw=1.0, zorder=4)
    yy = np.linspace(-rh, rh, 7)
    ax.plot(xe + np.array([0, 1.2, -1.2, 1.2, -1.2, 1.2, 0]), y0 + yy, color="k", lw=0.7, zorder=4)
    # bores (hidden): 8 mm through the thread and hex, 5 mm minimum through the plug
    for s in (1, -1):
        ax.plot([xh0, xh1], [y0 + s * r_b] * 2, **HID, zorder=5)
        ax.plot([xh1, xc1], [y0 + s * q["min_bore"] / 2] * 2, **HID, zorder=5)
        ax.plot([xc1, xe], [y0 + s * 3.2] * 2, **HID, zorder=5)
    return dict(thread_end=xt, hex=(xh1, xh0), nose=(xn1, xh1), coupler=(xc1, xn1), hose_end=xe)


def _angle_label(ax, x, y, text, dx, dy, fs=7.5, **kw):
    ax.annotate(text, xy=(x, y), xytext=(x + dx, y + dy), fontsize=fs, ha="center", va="center",
                arrowprops=dict(arrowstyle="-", lw=0.5, color="0.3"),
                bbox=dict(fc="white", ec="none", pad=0.3), **kw)


def _leader(ax, xy, xytext, text, fs=7.5, ha="left", color="0.1"):
    ax.annotate(text, xy=xy, xytext=xytext, fontsize=fs, ha=ha, va="center", color=color,
                arrowprops=dict(arrowstyle="-|>", lw=0.5, color="0.25", mutation_scale=6, shrinkA=1, shrinkB=0),
                bbox=dict(fc="white", ec="none", pad=0.3))


def _jet_d_expanded(cfg: DesignConfig) -> tuple[float, float]:
    """Fully expanded jet diameter at the start of the run [m] and the jet reaction [N]."""
    st = supply.supply_state(cfg.tank.p0, cfg.tank.T0, cfg, nozzle_cd=cfg.nozzle.cd)
    js = nozzle.jet_state(st.p_nozzle_in, st.T_nozzle_in, throat_d=cfg.nozzle.throat_d,
                          ke_efficiency=cfg.nozzle.ke_efficiency, cd=cfg.nozzle.cd)
    return float(js.d_expanded), float(js.c)



def _hdim(ax, x0, x1, y, text, y0=None, y1=None, fs=7):
    """Horizontal dimension at height y with extension lines from (x0, y0) and (x1, y1)."""
    for x, yf in ((x0, y0), (x1, y1)):
        if yf is not None:
            ax.plot([x, x], [yf, y + math.copysign(0.8, y - yf)], color="0.35", lw=0.5)
    _dim(ax, (x0, y), (x1, y), 0, text, fs=fs)


def _vdim(ax, x, y0, y1, text, x0=None, x1=None, fs=7):
    """Vertical dimension at x with extension lines from (x0, y0) and (x1, y1)."""
    for xf, y in ((x0, y0), (x1, y1)):
        if xf is not None:
            ax.plot([xf, x + math.copysign(0.8, x - xf)], [y, y], color="0.35", lw=0.5)
    _dim(ax, (x, y0), (x, y1), 0, text, side=-1, fs=fs)


def _break(ax, x0, x1, y, amp=1.0):
    """Zig-zag break line from x0 to x1 at height y."""
    xs = np.linspace(x0, x1, 9)
    ax.plot(xs, y + amp * np.array([0, 1, -1, 1, -1, 1, -1, 1, 0]) * 0.6, color="k", lw=0.6)


# ---- panels -------------------------------------------------------------------------

def _main_view(ax, lay: nl.NozzleLayout, bp: BucketParams, d_jet: float, ms: float):
    """Wheel plane, looking along the shaft. Plot x = Y (jet), plot y = X (radial)."""
    R, Rt = lay.pitch_r * MM, lay.tip_r * MM
    ye, yc = lay.exit_y * MM, lay.contact_y * MM
    L = lay.overall_len * MM
    r_in, r_out = bp.rim_r
    xlo, xhi = 70.0, 132.0
    th = np.linspace(-math.pi / 2, math.pi / 2, 721)

    def circ(r):
        return r * np.sin(th), r * np.cos(th)

    # disc, rim ring, tip and pitch circles
    ax.fill_between(*circ(r_in), xlo - 5, color="0.95", zorder=0)
    for r in (r_in, r_out):
        ax.plot(*circ(r), color="k", lw=0.8, zorder=1)
    ax.plot(*circ(Rt), color="0.35", lw=0.7, ls=(0, (5, 3)), zorder=1)
    ax.plot(*circ(R), **CL, zorder=1)

    # buckets at their true angles: the view is along the shaft, so rotating the bucket
    # about Z rotates its projected outline in the view plane
    vis, hid = _hlr_lines(build_bucket(bp), (0, 0, -1), (0, 1, 0))
    step = 360.0 / bp.n_buckets
    for k in range(-4, 3):
        a = math.radians(k * step)
        c, s = math.cos(a), math.sin(a)

        def tf(l):                       # l = (Y, X) at angle 0 -> rotated (Y, X)
            y, x = l[:, 0], l[:, 1]
            return np.c_[x * s + y * c, x * c - y * s]

        _plot(ax, [tf(l) for l in vis], [tf(l) for l in hid], lw=0.8)

    # jet: centre line and a lightly shaded spreading band from the exit to Y = 0
    ax.plot([ye - L - 80, 62], [R, R], **CL, zorder=2)
    yy = np.linspace(ye, 0.0, 120)
    dj = nozzle.jet_spread((yy - ye) / MM, d_jet) * MM
    ax.fill_between(yy, R - dj / 2, R + dj / 2, color="tab:blue", alpha=0.18, lw=0, zorder=2)
    for sgn in (1, -1):
        ax.plot(yy, R + sgn * dj / 2, color="tab:blue", lw=0.4, zorder=2)

    # nozzle and fitting
    _draw_nozzle(ax, lay, ye, R)
    xm = ye - L
    q = _draw_qd(ax, lay, xm, R)

    # labels for the hardware
    top = R + 27
    _leader(ax, (0.5 * sum(q["coupler"]), R + QD["coupler_d"] / 2), (q["hose_end"] - 2, top),
            "quick-connect coupler on the 1/4 in hose")
    _leader(ax, (xm + 6, R + 6.1), (xm - 14, top), "female 1/4 NPT port")
    _leader(ax, (ye - 16, R + 3.6 + 16 * math.tan(math.radians(lay.taper_half_angle_deg)) + 0.3),
            (xm + 20, top), f"nozzle body, {lay.body_d * MM:.0f} OD (in section)")
    hx = 0.5 * sum(q["hex"])
    _leader(ax, (hx, R - QD["hex_corners"] / 2), (q["hose_end"] - 2, xlo + 8),
            "1/4 NPT male quick-connect plug (supplied side), 5 mm min bore")
    ax.text(ye + 17, R + 12.5, f"jet: {d_jet * MM:.1f} expanded, ~{dj[-1]:.0f} outer at Y = 0",
            fontsize=7.5, color="tab:blue", ha="left", bbox=dict(fc="white", ec="none", pad=0.3))

    # dimensions along the jet
    _dim(ax, (ye, R), (yc, R), 9, f"standoff {lay.standoff * MM:.1f}", fs=7.5)
    _dim(ax, (ye, R), (0, R), 19, f"free jet, exit to square bucket {lay.jet_path_to_square * MM:.1f}", fs=7.5)
    ax.plot([yc, yc], [R + 0.5, Rt + 0.2], color="0.35", lw=0.5)
    for yv in (yc, 0.0):
        ax.plot([yv, yv], [xlo + 3, R - 1], color="0.35", lw=0.5)
    _dim(ax, (yc, xlo + 4), (0, xlo + 4), 0, f"tip-circle crossing to tangent point {-yc:.1f}", fs=7.5)
    ax.plot([yc, 0], [R, R], "o", ms=3, color="k", zorder=6)
    ax.text(yc + 1.0, R + 1.4, "first contact", fontsize=7, zorder=6)
    ax.text(1.0, R + 1.4, "tangent point,\nbucket square (Y = 0)", fontsize=7, va="bottom", zorder=6)

    # minimum clearance between the nozzle outline and the tip circle
    s, c = lay.clearance()
    i = int(np.argmin(c))
    yv = (lay.exit_y - s[i]) * MM
    x_n = R - float(lay.outer_radius(s[i])) * MM
    x_t = math.sqrt(Rt ** 2 - yv ** 2)
    ax.annotate("", xy=(yv, x_t), xytext=(yv, x_n),
                arrowprops=dict(arrowstyle="<|-|>", lw=0.6, mutation_scale=6, shrinkA=0, shrinkB=0), zorder=7)
    _leader(ax, (yv, 0.5 * (x_n + x_t)), (yv - 38, xlo + 16),
            f"min clearance {c[i] * MM:.1f} to the tip circle, at the exit lip (gap required {lay.gap * MM:.1f})\n"
            f"minimum standoff {ms * MM:.1f} mm for {lay.gap * MM:.1f} mm clearance")

    # circle labels
    ax.text(10, Rt + 1.3, f"bucket tip circle r {Rt:.2f}", fontsize=7.5, color="0.3", rotation=-6)
    _leader(ax, (-60.0, math.sqrt(R ** 2 - 60.0 ** 2)), (-100, 73.5),
            f"pitch circle r {R:.1f} (jet centre line)", color="tab:blue")
    ax.text(19, 0.5 * (r_in + r_out) - 2.5, f"rim ring r {r_in:.1f}-{r_out:.1f}", fontsize=7, color="0.3",
            rotation=-11, ha="center", va="center")
    ax.text(5, 73.5, "printed wheel disc", fontsize=7.5, color="0.4")

    # direction of rotation (buckets move with the jet)
    a0, a1 = math.radians(10), math.radians(26)
    ar = np.linspace(a0, a1, 40)
    rr = 118.0
    ax.plot(rr * np.sin(ar), rr * np.cos(ar), color="tab:red", lw=1.0)
    ax.annotate("", xy=(rr * math.sin(a1), rr * math.cos(a1)),
                xytext=(rr * math.sin(a1 - 0.02), rr * math.cos(a1 - 0.02)),
                arrowprops=dict(arrowstyle="-|>", color="tab:red", lw=1.0, mutation_scale=10))
    ax.text(rr * math.sin(0.31) + 1, rr * math.cos(0.31) + 2.2, "rotation", color="tab:red", fontsize=8,
            ha="center", rotation=-18)

    ax.set_xlim(q["hose_end"] - 4, 64)
    ax.set_ylim(xlo, xhi)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Nozzle on the wheel, looking along the shaft (jet centre line on the pitch radius)",
                 fontsize=10)


def _detail_view(ax, lay: nl.NozzleLayout):
    """Nozzle longitudinal section. Plot x = -u (exit at 0, flow left to right), y = r."""
    _draw_nozzle(ax, lay, 0.0, 0.0)
    inner, _ = lay.profile()
    (u0, re), (u1, rt), (u2, _), (u3, rb), (u4, _), (u5, rp), (u6, _) = [(u * MM, r * MM) for u, r in inner]
    L = lay.overall_len * MM
    rtip, rbody = lay.tip_od / 2 * MM, lay.body_d / 2 * MM
    ut = lay.taper_len * MM
    tap = math.tan(math.radians(lay.taper_half_angle_deg))
    ax.plot([-L - 3, 4], [0, 0], **CL)

    # diameters
    _vdim(ax, 3.0, -re, re, f"exit {2 * re:.2f}", 0.3, 0.3)
    _vdim(ax, 8.0, -rtip, rtip, f"tip OD {2 * rtip:.1f}", 0.3, 0.3)
    _vdim(ax, -L - 4.0, -rbody, rbody, f"body OD {2 * rbody:.0f}", -L, -L)
    _dim(ax, (-0.5 * (u1 + u2), -rt), (-0.5 * (u1 + u2), rt), 0, "", fs=6)
    _dim(ax, (-18, -rb), (-18, rb), 0, f"{2 * rb:.1f}", side=-1, fs=7)
    _dim(ax, (-L + 5, -rp), (-L + 5, rp), 0, f"{2 * rp:.1f}", side=-1, fs=7)

    # axial lengths: flow passages below, outside lengths above
    _hdim(ax, -u1, 0, -13.5, f"{u1:.1f}", -rt, -re)
    _hdim(ax, -u2, -u1, -16.5, f"{u2 - u1:.1f}", -rt, -rt)
    _hdim(ax, -u3, -u2, -13.5, f"{u3 - u2:.1f}", -rb, -rt)
    _hdim(ax, -u4, -u3, -13.5, f"8 mm bore {u4 - u3:.1f}", -rb, -rb)
    _hdim(ax, -L, -ut, 13.5, f"port depth {lay.port_depth * MM:.0f}", rbody, rbody)
    _hdim(ax, -ut, 0, 13.5, f"taper {ut:.1f}", rbody, rtip)
    _hdim(ax, -L, 0, 17.5, f"overall {L:.1f}", None, None)
    ax.plot([0, 0], [rtip + 0.3, 18.3], color="0.35", lw=0.5)
    ax.plot([-L, -L], [rbody + 0.3, 18.3], color="0.35", lw=0.5)

    # features on the right, port on the left
    x_t = 13.0
    _leader(ax, (-0.5 * u1, 0.5 * (re + rt) - 0.1), (x_t, 9.0),
            f"diverging {lay.diverge_half_angle_deg:.0f} deg half angle, exit {2 * re:.2f}")
    _leader(ax, (-0.5 * (u1 + u2), rt - 0.6), (x_t, 4.5),
            f"throat {2 * rt:.2f}, land {u2 - u1:.1f}")
    _leader(ax, (-0.5 * (u2 + u3), -0.5 * (rt + rb)), (x_t, -4.5),
            f"converging {lay.converge_half_angle_deg:.0f} deg half angle from the {2 * rb:.0f} mm bore")
    _leader(ax, (-12, -(rtip + 12 * tap) - 0.1), (x_t, -9.0),
            f"outer taper {lay.taper_half_angle_deg:.0f} deg half angle, wall {lay.tip_wall * MM:.1f} at the lip")
    _leader(ax, (-L + 2.5, rp + 0.3), (-L - 33, 8.0),
            "1/4 NPT female port\n7/16 in (11.1) tap drill\n~10 mm thread, 118 deg\ndrill point")
    _leader(ax, (-u4 + 3, -rb + 0.3), (-L - 33, -8.0),
            "8 mm bore matches the\nquick-connect plug bore")
    ax.set_xlim(-L - 35, 70)
    ax.set_ylim(-19.5, 20.5)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Nozzle section (threads not drawn; flow left to right)", fontsize=10)


def _meridional_geometry(ax, lay: nl.NozzleLayout, bp: BucketParams, d_jet: float, bucket_sec, zs: float):
    """Everything in the section through the shaft and the jet. Plot x = Z, plot y = X."""
    from matplotlib.patches import Rectangle, Circle

    h = HUB
    R, Rt = lay.pitch_r * MM, lay.tip_r * MM
    r_in, r_out = bp.rim_r
    t, td = h["plate_t"], h["disc_t"] / 2
    z_sh = (td, td + t)                     # shoulder plate (19 mm hole) against the disc
    z_bp = (td + t, td + 2 * t)             # bearing plate (22 mm bore)
    z_b = (td + t, td + t + h["brg_w"])     # bearing seated against the shoulder plate

    def rect(z0, z1, x0, x1, mirror_z=True, mirror_x=True, **kw):
        style = dict(fc="white", ec="k", lw=0.9)
        style.update(kw)
        for sz in ((1, -1) if mirror_z else (1,)):
            for sx in ((1, -1) if mirror_x else (1,)):
                za, zb = sorted((sz * z0, sz * z1))
                xa, xb = sorted((sx * x0, sx * x1))
                ax.add_patch(Rectangle((za, xa), zb - za, xb - xa, **style))

    # shaft (stationary), disc and rim ring
    ax.add_patch(Rectangle((-60, -h["shaft_d"] / 2), 120, h["shaft_d"], fc="0.9", ec="k", lw=0.9))
    rect(-td, td, h["disc_hole_r"], r_in + 0.5, mirror_z=False, fc="0.9", hatch="////", lw=0.9)
    rect(-bp.rim_width / 2, bp.rim_width / 2, r_in, r_out, mirror_z=False, mirror_x=False, fc="0.9",
         hatch="////", lw=0.9)
    # aluminum hub plates, bearings, spacer and collars
    rect(*z_sh, h["shoulder_hole"] / 2, h["plate_r"], fc="0.75", hatch="xxxx", lw=0.8)
    rect(*z_bp, h["brg_d"] / 2, h["plate_r"], fc="0.75", hatch="xxxx", lw=0.8)
    for sz in (1, -1):
        for sx in (1, -1):
            za, zb = sorted((sz * z_b[0], sz * z_b[1]))
            xa, xb = sorted((sx * h["shaft_d"] / 2, sx * h["brg_d"] / 2))
            ax.add_patch(Rectangle((za, xa), zb - za, xb - xa, fc="white", ec="k", lw=0.9))
            ax.plot([za, zb], [xa, xb], color="k", lw=0.5)
            ax.plot([za, zb], [xb, xa], color="k", lw=0.5)
    rect(0, z_b[0], h["shaft_d"] / 2, h["brg_inner_d"] / 2 - 0.3, fc="0.97", lw=0.6)
    rect(z_b[1], z_b[1] + h["collar_w"], h["shaft_d"] / 2, h["collar_d"] / 2, fc="0.97", lw=0.6)
    zb_ = td + 2 * t
    for sx in (1, -1):
        x = sx * h["bolt_r"]
        ax.add_patch(Rectangle((-zb_ - 2.8, x - h["bolt_d"] / 2), 2 * zb_ + 5.6, h["bolt_d"], fc="white",
                               ec="k", lw=0.6, zorder=3))
        ax.plot([-zb_ - 5, zb_ + 5], [x, x], **CL)

    # bucket section, jet end-on, nozzle beyond (dashed)
    for l in bucket_sec:
        ax.plot(l[:, 0], l[:, 1], color="k", lw=1.1)
    ax.add_patch(Circle((0, R), d_jet * MM / 2, fc="tab:blue", alpha=0.35, ec="tab:blue", lw=0.8, zorder=4))
    for d in (lay.tip_od, lay.body_d):
        ax.add_patch(Circle((0, R), d * MM / 2, fill=False, zorder=4, **HID))

    # stationary PLA shroud round the bucket path, open at the sides for the exhaust
    rs0 = Rt + h["shroud_gap"]
    shroud = dict(fc="0.93", ec="k", lw=0.8, hatch="....")
    ax.add_patch(Rectangle((-zs, rs0), 2 * zs, h["shroud_t"], **shroud))
    for z0 in (-zs, zs - h["shroud_t"]):
        ax.add_patch(Rectangle((z0, rs0 - 6), h["shroud_t"], 6, **shroud))
    # exhaust leaving the lips sideways
    for sz in (1, -1):
        for x in (R - 5, R + 3):
            ax.annotate("", xy=(sz * 31, x - 2.0), xytext=(sz * (bp.width / 2 + 0.5), x),
                        arrowprops=dict(arrowstyle="-|>", color="tab:green", lw=0.9, mutation_scale=8),
                        annotation_clip=True)

    # centre lines
    ax.plot([-62, 62], [0, 0], **CL)
    ax.plot([0, 0], [-10, Rt + 10], **CL)
    ax.plot([-45, 45], [R, R], **CL)
    return dict(z_sh=z_sh, z_bp=z_bp, z_b=z_b, zb_=zb_, rs0=rs0)


def _meridional_view(fig, rect_top, rect_bot, lay: nl.NozzleLayout, bp: BucketParams, d_jet: float):
    """Section through the shaft and the jet, with the middle of the disc broken out.

    Two axes at the same scale: the hub (bottom) and the rim, buckets and shroud (top).
    """
    R, Rt = lay.pitch_r * MM, lay.tip_r * MM
    r_in, r_out = bp.rim_r
    h = HUB
    y_cut = 4.5
    sec = _section_lines(build_bucket(bp), (0, y_cut, 0), (0, 1, 0), (0, 0, 1))
    zs = 23.0
    zl = (-68.0, 62.0)
    # match the data aspect to the axes boxes so both share one scale
    fw, fh = fig.get_size_inches()
    scale = rect_top[2] * fw / (zl[1] - zl[0])                     # in per mm
    top_h = rect_top[3] * fh / scale
    bot_h = rect_bot[3] * fh / scale
    xt0, xb0 = 76.0, -13.0

    at = fig.add_axes(rect_top)
    ab = fig.add_axes(rect_bot)
    for ax, ylo, yh in ((at, xt0, top_h), (ab, xb0, bot_h)):
        g = _meridional_geometry(ax, lay, bp, d_jet, sec, zs)
        ax.set_xlim(*zl)
        ax.set_ylim(ylo, ylo + yh)
        ax.set_aspect("equal")
        ax.axis("off")
    # break lines across the disc
    _break(at, -5.5, 5.5, xt0 + 0.8)
    _break(ab, -5.5, 5.5, xb0 + bot_h - 0.8)
    ab.text(5, xb0 + bot_h - 1.5, "disc broken out", fontsize=6.5, color="0.4", va="top")

    # radial dimensions from the shaft axis, running through the break
    for z, r, txt in ((53.0, R, f"pitch r {R:.1f}"), (58.5, Rt, f"tip r {Rt:.2f}")):
        at.annotate("", xy=(z, r), xytext=(z, xt0), arrowprops=dict(arrowstyle="-|>", lw=0.6, color="0.15",
                                                                     mutation_scale=7, shrinkA=0, shrinkB=0))
        at.plot([z - 0.2, z + 0.2], [xt0, xt0], color="w")
        ab.annotate("", xy=(z, 0), xytext=(z, xb0 + bot_h), arrowprops=dict(
            arrowstyle="-|>", lw=0.6, color="0.15", mutation_scale=7, shrinkA=0, shrinkB=0))
        at.text(z - 1.0, xt0 + 6, txt, rotation=90, fontsize=7, ha="center", va="bottom",
                bbox=dict(fc="white", ec="none", pad=0.4))
    at.plot([3, 54], [R, R], color="0.35", lw=0.5)
    at.plot([24, 59.5], [Rt, Rt], color="0.35", lw=0.5)
    ab.plot([0, 59.5], [0, 0], color="0.35", lw=0.5)
    _dim(at, (-bp.width / 2, Rt), (bp.width / 2, Rt), 12.5, f"bucket B {bp.width:.0f}", fs=7)
    _dim(at, (-bp.rim_width / 2, r_in), (bp.rim_width / 2, r_in), -3.5, f"rim {bp.rim_width:.0f}", fs=7)
    _dim(ab, (-h["disc_t"] / 2, 30), (h["disc_t"] / 2, 30), 0, "", fs=7)
    ab.plot([-h["disc_t"] / 2 - 4, -h["disc_t"] / 2], [30, 30], color="0.15", lw=0.6)

    # top labels
    f = 7
    _leader(at, (-3.5, R + 9.5), (-67, Rt + 22), "jet end-on (7); nozzle tip and 22 body\nbeyond, dashed",
            fs=f, color="tab:blue")
    _leader(at, (-zs + 1.5, g["rs0"] + 2.5), (-67, Rt + 13),
            f"PLA shroud, {h['shroud_gap']:.1f} radial gap to the tips\n(cut out where the nozzle passes)", fs=f)
    at.text(-67, R - 1.5, "exhaust leaves the bucket\nlips sideways (axially):\nkeep the sides open or\n"
            "ducted away", fontsize=f, color="tab:green", va="center")
    _leader(at, (-bp.rim_width / 2 + 1.5, r_in + 1.5), (-67, 88.0), "rim ring", fs=f)
    _leader(at, (-2.0, 80), (-67, 79.5), f"printed disc {h['disc_t']:.0f} thick", fs=f)
    at.text(62, Rt + 24, "rough layout, hub details to be finalised", fontsize=8, ha="right", va="center",
            color="tab:red", bbox=dict(fc="white", ec="tab:red", lw=0.6, pad=2))
    _leader(at, (14, Rt + 0.75), (27, Rt + 8.5), f"{h['shroud_gap']:.1f} gap", fs=f)

    # bottom labels
    _leader(ab, (-g["z_b"][0] - 3.5, 7.5), (-67, 3), "608 bearing 8x22x7 (2 off),\nouter ring turns", fs=f)
    _leader(ab, (-0.5 * sum(g["z_bp"]), 16), (-67, 13.5), "1/8 in Al plate, 22 bore\n(bearing seat)", fs=f)
    _leader(ab, (-0.5 * sum(g["z_sh"]), 31), (-67, 24.5), "1/8 in Al plate, ~19 hole\n(shoulder), both sides",
            fs=f)
    _leader(ab, (-45, -2.5), (-67, -5.5), "8 mm linear rod, stationary", fs=f)
    _leader(ab, (g["z_b"][1] + 4, 6.5), (24, 5), "collar / spacer (sketch)", fs=f)
    _leader(ab, (g["zb_"] + 2.0, h["bolt_r"]), (24, 18), "through bolts on r >= 22\n(plates, disc, pulley)", fs=f)
    _leader(ab, (h["disc_t"] / 2, 30), (24, 31), f"disc {h['disc_t']:.0f}", fs=f)
    at.set_title(f"Wheel section through the shaft and the jet (buckets cut at Y = {y_cut:.1f})", fontsize=10)


# ---- drawing and main -------------------------------------------------------------

def drawing(lay: nl.NozzleLayout, dd, bp: BucketParams | None = None, path: str | Path = "cad/nozzle/nozzle_layout.png",
            cfg: DesignConfig | None = None) -> Path:
    """Main view, nozzle section, wheel section and title block on one sheet (PNG, 150 dpi)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cfg = cfg or load_config()
    bp = bp or BucketParams()
    d_jet, c = _jet_d_expanded(cfg)
    ms = nl.min_standoff(lay)
    p_mean, _, p_start = nl.mean_inlet_pressure(cfg)
    loads = nl.bracket_loads(cfg)

    fig = plt.figure(figsize=(16.5, 11.0))
    fig.patch.set_facecolor("white")
    fig.suptitle("Nozzle and fitting on the wheel, layout (dimensions in mm)", fontsize=15, x=0.03, ha="left")

    _main_view(fig.add_axes([0.02, 0.555, 0.96, 0.38]), lay, bp, d_jet, ms)
    _detail_view(fig.add_axes([0.02, 0.215, 0.56, 0.31]), lay)
    _meridional_view(fig, [0.60, 0.245, 0.39, 0.27], [0.60, 0.02, 0.39, 0.215], lay, bp, d_jet)

    info = [
        ("Throat / exit", f"{lay.throat_d * MM:.2f} / {lay.exit_d * MM:.2f}  (area ratio {dd.area_ratio:.2f})"),
        ("Design inlet", f"{gas.pa_to_psig(p_mean):.0f} psig (run mean); {gas.pa_to_psig(p_start):.0f} psig at start"),
        ("Jet d", f"{d_jet * MM:.1f} expanded, ~{nozzle.jet_spread(lay.standoff, d_jet) * MM:.1f} at first contact"),
        ("Jet reaction", f"{loads['thrust']:.1f} N at start (c {c:.0f} m/s); clamp the 22 body"),
        ("Standoff", f"{lay.standoff * MM:.1f}  (minimum {ms * MM:.1f} for {lay.gap * MM:.1f} gap)"),
        ("Clearance", f"{lay.min_clearance * MM:.2f} to the tip circle, at the exit lip"),
        ("Nozzle length", f"{lay.overall_len * MM:.1f} overall, {lay.body_d * MM:.0f} OD body, "
                          f"{lay.tip_od * MM:.1f} OD tip"),
        ("Material", "brass or 6061 preferred; SLS PA12 only if the throat\nis drilled / reamed after printing "
                     "and the part\nis proof tested (see docs)"),
    ]
    tb = fig.add_axes([0.03, 0.02, 0.55, 0.165])
    tb.axis("off")
    for i, (k, v) in enumerate(info):
        col, row = divmod(i, 4)
        tb.text(0.01 + col * 0.5, 0.92 - row * 0.235, f"{k}:", fontsize=8.5, weight="bold", transform=tb.transAxes,
                va="top")
        tb.text(0.13 + col * 0.5, 0.92 - row * 0.235, v, fontsize=8.5, transform=tb.transAxes, va="top")
    tb.add_patch(plt.Rectangle((0, -0.04), 1, 1.04, fill=False, transform=tb.transAxes, lw=1))
    tb.text(0.995, 0.98, "hackallax.cadgen.nozzle_drawing", fontsize=7, ha="right", va="top",
            transform=tb.transAxes, color="0.4")

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def main(out_dir: str | Path = "cad/nozzle", cfg: DesignConfig | None = None) -> dict:
    """Write nozzle.step and nozzle_layout.png for the baseline design into `out_dir`."""
    cfg = cfg or load_config()
    lay, dd = nl.design_nozzle(cfg)
    bp = BucketParams()
    out = Path(out_dir)
    step, solid = nl.build_step(lay, out / "nozzle.step")
    files = dict(step=Path(step), drawing=drawing(lay, dd, bp, out / "nozzle_layout.png", cfg))
    print(f"nozzle: overall {lay.overall_len * MM:.1f} mm, volume {solid.Volume():.0f} mm^3, "
          f"standoff {lay.standoff * MM:.1f} mm, clearance {lay.min_clearance * MM:.2f} mm")
    for k, v in files.items():
        print(k, v)
    return files


if __name__ == "__main__":
    main()
