"""Bolt-on bucket STEP, aluminum plate DXF and a drawing for the recommended sandwich joint.

Needs CadQuery. Units mm. Geometry comes from `hackallax.bucket_mount.MountDesign`; the
analysis is in `hackallax.bucket_mount` and `docs/bucket-mount.md`.

    python -m hackallax.cadgen.bucket_mount

writes to `cad/archive/bolt-on-bucket-m4/` (superseded by the 6-32 buckets in cad/final):
    bolt_on_bucket.step       one bucket with its tab and bolt holes, wheel frame
    bucket_plate.dxf          one of the two identical aluminum plates (cut two)
    bolt_on_bucket.png        plate layout, bucket side and front views, notes
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

try:
    import cadquery as cq
except ImportError as e:  # pragma: no cover
    raise ImportError("hackallax.cadgen needs CadQuery: pip install cadquery") from e

from .. import bucket_mount as bmt
from . import pelton_bucket as pb

#: Clearance hole for the bolts in the aluminum and the tab [mm] (M4 close fit).
CLEARANCE = {3.0: 3.4, 4.0: 4.4, 5.0: 5.5}
#: Hub bolt circle and holes [mm] (plates bolt to the hub; adjust to the real hub).
HUB_BOLT_R = 22.0
HUB_BOLT_N = 4
#: Optional lightening holes between the hub and the bucket bolts [mm]. Off by default: they
#: save only about 3 W of 30 s average (inertia) and the ligaments between them would carry
#: several times the solid-disc hoop stress in a runaway.
LIGHTEN_R = 45.0
LIGHTEN_D = 26.0
LIGHTEN_N = 8


def plate_profile(m: bmt.MountDesign | None = None, lighten: bool = False) -> "cq.Workplane":
    """2D profile of one plate (XY plane): outer circle, bore, bucket bolt holes, hub holes."""
    m = bmt.resolved(m or bmt.MountDesign())
    wp = cq.Workplane("XY").circle(m.disc_r).circle(m.hub_r)
    pts = []
    for i in range(m.n_buckets):
        a = 2 * math.pi * i / m.n_buckets
        ca, sa = math.cos(a), math.sin(a)
        for (x, y) in m.bolts():
            pts.append((x * ca - y * sa, x * sa + y * ca))
    hub = [(HUB_BOLT_R * math.cos(2 * math.pi * k / HUB_BOLT_N + math.pi / 4),
            HUB_BOLT_R * math.sin(2 * math.pi * k / HUB_BOLT_N + math.pi / 4)) for k in range(HUB_BOLT_N)]
    prof = wp.extrude(m.plate_t)
    prof = prof.faces(">Z").workplane().pushPoints(pts).hole(CLEARANCE[m.bolt_d])
    prof = prof.faces(">Z").workplane().pushPoints(hub).hole(CLEARANCE[m.bolt_d])
    if lighten:
        lp = [(LIGHTEN_R * math.cos(2 * math.pi * k / LIGHTEN_N), LIGHTEN_R * math.sin(2 * math.pi * k / LIGHTEN_N))
              for k in range(LIGHTEN_N)]
        prof = prof.faces(">Z").workplane().pushPoints(lp).hole(LIGHTEN_D)
    return prof


def export_dxf(m: bmt.MountDesign | None = None, path: str | Path = "cad/archive/bolt-on-bucket-m4/bucket_plate.dxf") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    plate = plate_profile(m)
    cq.exporters.export(plate.section(), str(path))
    return path


def export_step(m: bmt.MountDesign | None = None, path: str | Path = "cad/archive/bolt-on-bucket-m4/bolt_on_bucket.step") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cq.exporters.export(bmt.build_mounted_bucket(bmt.resolved(m or bmt.MountDesign())), str(path))
    return path


def drawing(m: bmt.MountDesign | None = None, path: str | Path = "cad/archive/bolt-on-bucket-m4/bolt_on_bucket.png") -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Rectangle

    m = bmt.resolved(m or bmt.MountDesign())
    path = Path(path)
    body = bmt.build_mounted_bucket(m)
    bm = bmt.bucket_mass(m)
    x_lo, x_hi, y_lo, y_hi = m.tab_box()
    bolts = m.bolts()

    fig = plt.figure(figsize=(16.5, 10.5))
    gs = fig.add_gridspec(2, 3, left=0.03, right=0.98, top=0.92, bottom=0.05, wspace=0.12, hspace=0.15)
    fig.suptitle(f"Bolt-on bucket, tab clamped between two {m.plate_t} mm aluminum plates "
                 f"(dimensions in mm)", fontsize=15, x=0.03, ha="left")

    # plate layout, a quarter of the wheel
    ax = fig.add_subplot(gs[:, 0])
    for r in (m.disc_r, m.hub_r):
        ax.add_patch(Circle((0, 0), r, fill=False, lw=1.2))
    for k in range(HUB_BOLT_N):
        a = 2 * math.pi * k / HUB_BOLT_N + math.pi / 4
        ax.add_patch(Circle((HUB_BOLT_R * math.cos(a), HUB_BOLT_R * math.sin(a)), CLEARANCE[m.bolt_d] / 2,
                            fill=False, lw=0.8))
    vis, _ = pb._hlr_lines(body, (0, 0, 1), (1, 0, 0))
    for i in range(m.n_buckets):
        a = 2 * math.pi * i / m.n_buckets
        ca, sa = math.cos(a), math.sin(a)
        for (x, y) in bolts:
            ax.add_patch(Circle((x * ca - y * sa, x * sa + y * ca), CLEARANCE[m.bolt_d] / 2, fill=False, lw=0.8))
        if i < 7:
            for l in vis:
                ax.plot(l[:, 0] * ca - l[:, 1] * sa, l[:, 0] * sa + l[:, 1] * ca, lw=0.5, color="tab:blue")
    ax.plot([0, 0], [0, 0], "k+")
    ax.set_xlim(-25, 115)
    ax.set_ylim(-25, 115)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Plate (cut 2), buckets drawn on 7 stations", fontsize=11)

    # side view along z: tab in the plate plane
    ax = fig.add_subplot(gs[0, 1])
    pb._plot(ax, vis)
    ax.add_patch(Rectangle((x_lo - 4, y_lo - 6), m.disc_r - x_lo + 4, y_hi - y_lo + 12, fill=False,
                           ls="--", lw=0.6, color="0.5"))
    for (x, y) in bolts:
        ax.add_patch(Circle((x, y), CLEARANCE[m.bolt_d] / 2, fill=False, lw=0.8))
    pb._dim(ax, (x_lo, y_lo), (x_hi, y_lo), -4, f"tab {x_hi - x_lo:.1f}")
    pb._dim(ax, (bolts[1][0], y_hi), (bolts[0][0], y_hi), 4, f"{m.spacing:.0f}")
    pb._dim(ax, (bolts[0][0], y_hi), (m.disc_r, y_hi), 4, f"{m.edge_al:.0f}")
    pb._dim(ax, (x_lo, y_hi), (bolts[1][0], y_hi), 4, f"{m.edge_tab:.0f}")
    pb._dim(ax, (x_lo - 1, y_lo), (x_lo - 1, y_hi), 3, f"{y_hi - y_lo:.0f}", side=-1)
    ax.text(m.disc_r - 1, y_lo - 8, "plate edge r 89 (dashed)", fontsize=7, ha="right")
    ax.text(x_lo, y_hi + 12, "radial (x) to the right, jet / motion (+y) up", fontsize=8)
    ax.set_title("Side view along the axle", fontsize=11)

    # front view along +y: tab thickness between plates
    ax = fig.add_subplot(gs[0, 2])
    vf, hf = pb._hlr_lines(body, (0, 1, 0), (0, 0, 1))
    pb._plot(ax, vf, hf)
    for s in (-1, 1):
        z0 = s * m.tab_t / 2
        ax.add_patch(Rectangle((min(z0, z0 + s * m.plate_t), x_lo - 6), m.plate_t, m.disc_r - x_lo + 6,
                               fc="0.85", ec="0.3", lw=0.6))
    pb._dim(ax, (-m.tab_t / 2, x_lo - 8), (m.tab_t / 2, x_lo - 8), -2, f"{m.tab_t:.0f}")
    ax.text(m.tab_t / 2 + m.plate_t + 1, x_lo, f"2 plates\n{m.plate_t} mm", fontsize=8)
    ax.set_title("Front view into the cup, plates shaded", fontsize=11)

    # notes
    ax = fig.add_subplot(gs[1, 1:])
    ax.axis("off")
    rows = []
    for key in ("bambu_pa6_cf", "bambu_ppa_cf", "hp_mjf_pa12", "bambu_pla_basic"):
        rho = bmt.mat.get_material(key).density
        r = bmt.check(m, key, torque_nm=0.3)
        n_sep, why = bmt.separation_rpm(m, key, torque_nm=0.3)
        rows.append(f"{key:16s} {bm.mass(rho) * 1e3:5.2f} g   worst SF at 8,700 rpm {r.worst.sf:4.1f} "
                    f"({r.worst.name})   separates about {n_sep:,.0f} rpm")
    text = "\n".join([
        f"Bucket: cup from cadgen.pelton_bucket (no root block) plus a {m.tab_t:.0f} mm flat tab, "
        f"{y_hi - y_lo:.0f} wide, neck {m.neck_w} wide into the cup back, fillet r {m.fillet:g} (not modelled).",
        f"Plate: OD {2 * m.disc_r:.0f}, bore {2 * m.hub_r:.0f}, {m.n_buckets} x 2 holes "
        f"{CLEARANCE[m.bolt_d]} at r {bolts[0][0]:.1f} and {bolts[1][0]:.1f}, hub holes {HUB_BOLT_N} x "
        f"{CLEARANCE[m.bolt_d]} on r {HUB_BOLT_R:.0f} (match the real hub), no lightening holes.",
        f"Bolts: 2 x M{m.bolt_d:g} through plate, tab, plate; nyloc nut, washers both sides, "
        f"snug only (about 0.3 N m). Holes {CLEARANCE[m.bolt_d]} mm.",
        "Print the tab flat on the bed (layers in the plane of the wheel). Weigh and sort buckets; "
        "place heaviest opposite next heaviest.",
        "Bolt group centred on the bucket's tangential centre of mass "
        f"(y = {m.y_g:.2f} from the cup opening plane).",
        "",
        *rows,
        "",
        "Checks and assumptions: hackallax/bucket_mount.py and docs/bucket-mount.md. "
        "Strength factors are typical values, not verified.",
    ])
    ax.text(0.0, 1.0, text, va="top", ha="left", fontsize=9, family="monospace")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def main(out_dir: str | Path = "cad/archive/bolt-on-bucket-m4") -> dict:
    out = Path(out_dir)
    m = bmt.MountDesign()
    files = {"step": export_step(m, out / "bolt_on_bucket.step"),
             "dxf": export_dxf(m, out / "bucket_plate.dxf"),
             "png": drawing(m, out / "bolt_on_bucket.png")}
    for k, v in files.items():
        print(k, v)
    return files


if __name__ == "__main__":
    main()
