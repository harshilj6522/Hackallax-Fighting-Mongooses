"""Presentation figures, generated from the models so they stay in step with the baseline.

    python -m hackallax.figures            # all figures into presentation/figures/
    python -m hackallax.figures ratio run  # only the named ones

Each figure's title states the conclusion, and a footnote lists the model and the
assumptions behind it. Colors follow a validated categorical order (blue, orange, aqua,
yellow); every series is direct-labeled because the lighter slots sit under 3:1 contrast.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from hackallax import config, simulate, gears  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "presentation" / "figures"

BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID, MUTED = "#191919", "#666666", "#e6e6e6", "#b8b8b8"
SIZE = (13.33, 7.5)  # 16:9 slide
DPI = 200

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 13, "axes.edgecolor": INK2,
    "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "lines.linewidth": 2.0, "legend.frameon": False, "axes.titlesize": 15,
})


def _fig(title: str, subtitle: str, note: str, nrows=1, ncols=1, **kw):
    fig, ax = plt.subplots(nrows, ncols, figsize=SIZE, **kw)
    fig.subplots_adjust(top=0.84, bottom=0.16, left=0.08, right=0.95)
    fig.text(0.08, 0.95, title, fontsize=22, weight="bold", color=INK, va="top")
    fig.text(0.08, 0.895, subtitle, fontsize=13, color=INK2, va="top")
    fig.text(0.08, 0.03, note, fontsize=9.5, color=INK2, va="bottom", wrap=True)
    return fig, ax


def _save(fig, name: str):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"  {name}.png")


def _cfg(**changes):
    cfg = config.load_config()
    for path, v in changes.items():
        obj, attr = path.split(".")
        setattr(getattr(cfg, obj), attr, v)
    if cfg.drive.type == "gears":
        cfg.wheel.belt_ratio = cfg.gears.z_gear / cfg.gears.z_pinion
    return cfg


def _run(cfg, windage="nominal", dt=5e-3):
    return simulate.simulate(cfg, dt=dt, loss_overrides=dict(bucket_cd=windage))


BASE_NOTE = ("Model: hackallax.simulate, 15 gal tank at 225 psig, 120 psig regulator, 5 mm hose restriction (Cd 0.7, guessed), "
             "5.0 mm throat, 200 mm Pelton with 24 buckets and shroud, 19/98 (5.16:1) aluminum gears, Baldor 2 hp into 10 ohm.")


# ---------------------------------------------------------------- 1. run timeline
def fig_run():
    cfg = _cfg()
    r = _run(cfg, dt=2e-3)
    avg = r.average_power
    pk, tpk = r.peak_1s
    i_drop = int(np.argmax(r.p_nozzle_in_psig < r.p_nozzle_in_psig[50] - 0.5))
    fig, axs = _fig(f"The regulator holds for {r.t[i_drop]:.0f} s, then the tank sets the score",
                    f"One simulated 30 s run: {avg:.0f} W average, {pk:.0f} W best 1 s",
                    BASE_NOTE + " Nominal windage.", nrows=3, ncols=1, sharex=True)
    fig.subplots_adjust(hspace=0.35)
    a, b, c = axs
    a.plot(r.t, r.p_nozzle_in_psig, color=BLUE)
    a.set_ylabel("Nozzle inlet\npsig")
    a.axvline(r.t[i_drop], color=MUTED, lw=1, ls="--")
    a.text(r.t[i_drop] - 0.3, r.p_nozzle_in_psig[50] * 0.45, f"regulator drops out at {r.t[i_drop]:.1f} s", ha="right", color=INK2, fontsize=11)
    b.plot(r.t, r.wheel_rpm, color=BLUE)
    b.set_ylabel("Wheel\nrpm")
    b.text(r.t[np.argmax(r.wheel_rpm)], r.wheel_rpm.max() * 1.04, f"peak {r.wheel_rpm.max():,.0f} rpm",
           color=INK, fontsize=11, ha="center")
    c.plot(r.t, r.load_power, color=BLUE)
    c.axhline(avg, color=INK2, lw=1, ls="--")
    c.text(29.8, avg + 25, f"30 s average {avg:.0f} W", ha="right", color=INK, fontsize=11)
    c.axvspan(tpk - 0.5, tpk + 0.5, color=YELLOW, alpha=0.35, lw=0)
    c.text(tpk + 0.7, pk * 0.98, f"best 1 s: {pk:.0f} W", color=INK, fontsize=11, va="top")
    c.set_ylabel("Electrical\nW")
    c.set_xlabel("Time, s")
    c.set_xlim(0, 30)
    for ax in axs:
        ax.set_ylim(bottom=0)
    _save(fig, "01_run_timeline")


# ---------------------------------------------------------------- 2. where the power goes
def fig_power_flow():
    from hackallax import losses
    cfg = _cfg()
    r = _run(cfg, dt=2e-3)
    i = int(np.argmax(r.load_power))
    _, model, _ = simulate.build_models(cfg)
    ratio = cfg.wheel.belt_ratio
    jet, shaft, load = r.jet_power[i], r.wheel_shaft_power[i], r.load_power[i]
    gen_in = shaft - r.loss_power[i]
    Tg = gen_in / r.omega[i]
    br = losses.loss_breakdown(r.omega[i], model, r.mdot[i], r.c[i], Tg)
    groups = {"Bucket windage": 0.0, "Disc windage": 0.0, "Jet entrainment and re-entry": 0.0,
              "Bearings": 0.0, "Gear mesh": 0.0}
    for k, v in br.items():
        kl = k.lower()
        if "bucket" in kl and "wind" in kl:
            groups["Bucket windage"] += v
        elif "disc" in kl or "wind" in kl:
            groups["Disc windage"] += v
        elif "bearing" in kl:
            groups["Bearings"] += v
        elif "gear" in kl:
            groups["Gear mesh"] += v
        elif "belt" in kl:
            pass
        else:
            groups["Jet entrainment and re-entry"] += v
    scale = r.loss_power[i] / max(sum(groups.values()), 1e-9)  # match the simulated total
    groups = {k: v * scale for k, v in groups.items()}
    steps = [("Jet kinetic power", jet, "total"),
             ("Bucket: leaving loss, friction, spill", jet - shaft, "loss")]
    steps += [(k, v, "loss") for k, v in sorted(groups.items(), key=lambda kv: -kv[1]) if v > 1]
    steps += [("Generator winding and drag", gen_in - load, "loss"), ("Electrical into 10 ohm", load, "total")]
    fig, ax = _fig(f"About {100 * load / jet:.0f}% of the jet's power reaches the resistor",
                   f"Power flow at the best 1 s ({r.wheel_rpm[i]:,.0f} rpm wheel, {r.p_nozzle_in_psig[i]:.0f} psig at the nozzle)",
                   BASE_NOTE + " Windage and friction factors are estimates; bucket windage is the least certain term.")
    level = jet
    ys = np.arange(len(steps))[::-1]
    for y, (name, v, kind) in zip(ys, steps):
        if kind == "total":
            ax.barh(y, v, color=BLUE, height=0.62)
            ax.text(v + 15, y, f"{v:,.0f} W", va="center", color=INK, fontsize=12, weight="bold")
        else:
            ax.barh(y, v, left=level - v, color=MUTED, height=0.62)
            ax.text(level + 15, y, f"-{v:,.0f} W ({100 * v / jet:.0f}%)", va="center", color=INK2, fontsize=12)
            level -= v
    ax.set_yticks(ys, [s[0] for s in steps])
    ax.set_xlabel("Power, W")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, jet * 1.18)
    fig.subplots_adjust(left=0.27)
    _save(fig, "02_power_flow")


# ---------------------------------------------------------------- 3. throat
def fig_throat():
    ds = [4.0, 4.25, 4.5, 4.75, 5.0, 5.25, 5.5, 5.75, 6.0]
    avg, pk = [], []
    for d in ds:
        r = _run(_cfg(**{"nozzle.throat_d": d * 1e-3}))
        avg.append(r.average_power)
        pk.append(r.peak_1s[0])
    fig, ax = _fig("A 5 mm throat balances flow against hose pressure drop",
                   "Bigger throats pull more air but the hose and quick-connect eat the pressure, and the tank empties sooner",
                   BASE_NOTE + " Throat swept with everything else fixed.")
    ax.plot(ds, pk, color=ORANGE, marker="o", ms=8)
    ax.plot(ds, avg, color=BLUE, marker="o", ms=8)
    ax.text(ds[-1] + 0.05, pk[-1], "best 1 s", color=INK, va="center")
    ax.text(ds[-1] + 0.05, avg[-1], "30 s average", color=INK, va="center")
    j = ds.index(5.0)
    ax.annotate(f"chosen: {avg[j]:.0f} W avg", (5.0, avg[j]), (5.0, avg[j] - 120), ha="center",
                color=INK, arrowprops=dict(arrowstyle="-", color=INK2))
    ax.set_xlabel("Nozzle throat diameter, mm")
    ax.set_ylabel("Electrical power, W")
    ax.set_xlim(3.9, 6.5)
    ax.set_ylim(0, max(pk) * 1.15)
    _save(fig, "03_throat")


# ---------------------------------------------------------------- 4. gear ratio
def fig_ratio():
    zp = 19
    zg = sorted(set(list(range(72, 153, 6)) + [98, 124]))  # 124/19 = 6.53, the old 15/98 ratio
    out = {"nominal": [], "low": []}
    for w in out:
        for g in zg:
            r = _run(_cfg(**{"gears.z_pinion": zp, "gears.z_gear": g}), windage=w)
            out[w].append(r.average_power)
    N = np.array(zg) / zp
    fig, ax = _fig("On 10 ohm the Baldor prefers about 6.5:1; 5.16:1 costs about 50 W",
                   "30 s average vs gear ratio into one 10 ohm resistor. Below 6:1 the generator holds the wheel back; 6.4 to 7.2:1 is flat",
                   BASE_NOTE + " Gear teeth swept on a 19T pinion. Bucket windage coefficient 0.10 nominal, 0.04 low (estimates).")
    ax.fill_between(N, out["nominal"], out["low"], color=BLUE, alpha=0.12, lw=0)
    ax.plot(N, out["low"], color=AQUA, marker="o", ms=6)
    ax.plot(N, out["nominal"], color=BLUE, marker="o", ms=6)
    ax.text(N[-1] + 0.06, out["low"][-1], "low windage", color=INK, va="center")
    ax.text(N[-1] + 0.06, out["nominal"][-1], "nominal windage", color=INK, va="center")
    j = zg.index(98)
    ax.scatter([N[j]], [out["nominal"][j]], s=140, color=BLUE, edgecolor="white", lw=2, zorder=5)
    ax.annotate(f"final 19/98 = 5.16:1\n{out['nominal'][j]:.0f} W", (N[j], out["nominal"][j]),
                (N[j] + 0.3, out["nominal"][j] - 130), color=INK, arrowprops=dict(arrowstyle="-", color=INK2))
    k = zg.index(124)
    ax.annotate(f"6.53:1 (old 15/98)\n{out['nominal'][k]:.0f} W", (N[k], out["nominal"][k]),
                (N[k] + 0.3, out["nominal"][k] - 130), color=INK2, arrowprops=dict(arrowstyle="-", color=INK2))
    ax.set_xlabel("Gear ratio, wheel rpm / generator rpm")
    ax.set_ylabel("30 s average, W")
    ax.set_xlim(N[0] - 0.1, N[-1] + 1.1)
    ax.set_ylim(0, max(out["low"]) * 1.12)
    _save(fig, "04_gear_ratio")


# ---------------------------------------------------------------- 4b. load at 5.16:1
def fig_load():
    Rs = [8, 10, 12, 14, 16, 18, 20, 22, 25, 28]
    avg, pk, amps = [], [], []
    for R in Rs:
        r = _run(_cfg(**{"generator.r_load": float(R)}))
        avg.append(r.average_power)
        pk.append(r.peak_1s[0])
        amps.append(float(np.nanmax(r.current)))
    fig, ax = _fig("At 5.16:1, a 15 to 20 ohm load wins the 50 W back",
                   "19/98 gears with the Baldor 2 hp: electrical power vs load resistance",
                   BASE_NOTE.replace(" into 10 ohm", "") + " Nominal windage. Peak current stays under the 10 A rating in every case.")
    ax.axvspan(15, 20, color=AQUA, alpha=0.12, lw=0)
    ax.plot(Rs, pk, color=ORANGE, marker="o", ms=8)
    ax.plot(Rs, avg, color=BLUE, marker="o", ms=8)
    ax.text(Rs[-1] + 0.4, pk[-1], "best 1 s", color=INK, va="center")
    ax.text(Rs[-1] + 0.4, avg[-1], "30 s average", color=INK, va="center")
    j = Rs.index(10)
    ax.annotate(f"one 10 ohm resistor: {avg[j]:.0f} W avg, {amps[j]:.1f} A", (10, avg[j]), (10.5, avg[j] - 140),
                color=INK, arrowprops=dict(arrowstyle="-", color=INK2))
    i = int(np.argmax(avg))
    ax.annotate(f"{Rs[i]} ohm: {avg[i]:.0f} W avg, {amps[i]:.1f} A", (Rs[i], avg[i]), (Rs[i] + 0.5, avg[i] - 90),
                color=INK, arrowprops=dict(arrowstyle="-", color=INK2))
    ax.text(17.5, 30, "15 to 20 ohm", ha="center", color=INK2)
    ax.set_xlabel("Load resistance, ohm")
    ax.set_ylabel("Electrical power, W")
    ax.set_xlim(7, 32)
    ax.set_ylim(0, max(pk) * 1.15)
    _save(fig, "04b_load_resistance")


# ---------------------------------------------------------------- 5. gear pairs
def fig_gear_pairs():
    pairs = [("19/98 (5.16:1), final", gears.GearPair(19, 98, plates_pinion=4, plates_gear=3)),
             ("15/98 (6.53:1), 4+3", gears.GearPair(15, 98, plates_pinion=4, plates_gear=3)),
             ("16/97, 4+3", gears.GearPair(16, 97, plates_pinion=4, plates_gear=3)),
             ("16/96, 3+3", gears.GearPair(16, 96)),
             ("17/86 (5:1), 4+3", gears.GearPair(17, 86, plates_pinion=4, plates_gear=3)),
             ("16/80 (5:1), 3+3", gears.GearPair(16, 80))]
    fig, axs = _fig("A fourth pinion plate nearly doubles the tooth margin",
                    "Laser-cut 1/8 in aluminum, module 2, 20 deg, checked at 822 W shaft power and 8,700 rpm",
                    "Lewis bending with the Barth cast velocity factor against 96.5 MPa (6061-T6 fatigue, alloy unconfirmed). "
                    "Mesh loss from Buckingham's sliding formula with friction 0.17, a guess. Contact stress (about 300 MPa) is above yield in every case, so expect flank wear.",
                    nrows=1, ncols=2)
    fig.subplots_adjust(wspace=0.55, left=0.17, top=0.78)
    names = [p[0] for p in pairs][::-1]
    marg = [100 * p[1].bending_margin(822, 8700) for p in pairs][::-1]
    loss = [100 * p[1].mesh_loss_fraction() for p in pairs][::-1]
    cols = [BLUE if n.startswith("19/98") else MUTED for n in names]
    y = np.arange(len(names))
    axs[0].barh(y, marg, color=cols, height=0.6)
    axs[0].set_yticks(y, names)
    axs[0].set_title("Pinion bending margin, %", loc="left", color=INK)
    for yi, v in zip(y, marg):
        axs[0].text(v + 3, yi, f"+{v:.0f}%", va="center", color=INK)
    axs[1].barh(y, loss, color=cols, height=0.6)
    axs[1].set_yticks(y, names)
    axs[1].set_title("Mesh loss, % of transmitted power", loc="left", color=INK)
    for yi, v in zip(y, loss):
        axs[1].text(v + 0.08, yi, f"{v:.1f}%", va="center", color=INK)
    for ax in axs:
        ax.grid(axis="y", visible=False)
    axs[0].set_xlim(0, max(marg) * 1.25)
    axs[1].set_xlim(0, max(loss) * 1.3)
    _save(fig, "05_gear_pairs")


# ---------------------------------------------------------------- 6/7. bolt-on buckets
def fig_buckets():
    from hackallax import bucket_mount as bm
    mats = [("bambu_pla_basic", "PLA", ORANGE), ("hp_mjf_pa12", "SLS PA12", YELLOW),
            ("bambu_pa6_cf", "PA6-CF", BLUE), ("bambu_ppa_cf", "PPA-CF", AQUA)]
    rpm = np.linspace(5000, 22000, 200)
    fig, ax = _fig("PA6-CF buckets survive a runaway; PLA does not",
                   "Bolt-on bucket in the two-plate sandwich, safety factor at the weakest check (the neck where cup meets tab)",
                   "Model: hackallax.bucket_mount. Plastic strengths are datasheet guesses (unverified) with shear, creep and fatigue factors assumed. "
                   "SF scaled as (separation rpm / rpm)^2. Moisture-conditioned PA6-CF; tab printed flat.")
    for key, label, col in mats:
        n_sep, _ = bm.separation_rpm(bucket_material=key)
        sf = (n_sep / rpm) ** 2
        ax.plot(rpm, sf, color=col)
        ax.text(22200, (n_sep / 22000) ** 2, f"{label}, off at {round(n_sep, -2):,.0f} rpm", color=INK, va="center", fontsize=12)
    for x, lab in ((bm.RPM_DESIGN, "design 8,700"), (bm.RPM_RUNAWAY_NOMINAL, "runaway, nominal windage"),
                   (bm.RPM_RUNAWAY_LOW, "runaway, low windage")):
        ax.axvline(x, color=MUTED, lw=1, ls="--")
        ax.text(x + 150, 0.55, lab, rotation=90, va="bottom", color=INK2, fontsize=11)
    ax.axhline(1, color=INK, lw=1)
    ax.text(21800, 1.08, "SF 1: bucket separates", ha="right", color=INK, fontsize=11)
    ax.set_yscale("log")
    ax.set_yticks([1, 2, 3, 5, 10], ["1", "2", "3", "5", "10"])
    ax.set_ylim(0.5, 10)
    ax.set_xlim(5000, 22000)
    ax.set_xlabel("Wheel speed, rpm")
    ax.set_ylabel("Safety factor")
    fig.subplots_adjust(right=0.8)
    _save(fig, "06_bucket_materials")

    labels = bm.LAYOUT_LABEL
    rows = []
    for lay in bm.LAYOUTS:
        n, _ = bm.separation_rpm(bm.MountDesign(layout=lay), bucket_material="bambu_pa6_cf")
        rows.append((labels.get(lay, lay), n))
    fig, ax = _fig("Sandwiching the tab between two plates beats any bolt pattern",
                   "Speed at which a PA6-CF bucket comes off, by attachment layout",
                   "Model: hackallax.bucket_mount, M4 bolts, 6 mm tab. On one plate the centrifugal pull sits 3 mm off the joint and bends the tab; "
                   "two plates remove that offset. Material data unverified.")
    y = np.arange(len(rows))
    vals = [v for _, v in rows]
    best = int(np.argmax(vals))
    ax.barh(y, vals, color=[BLUE if i == best else MUTED for i in range(len(rows))], height=0.6)
    ax.set_yticks(y, [n for n, _ in rows])
    for yi, v in zip(y, vals):
        ax.text(v + 250, yi, f"{round(v, -2):,.0f} rpm", va="center", color=INK)
    for x, lab, ha in ((bm.RPM_RUNAWAY_NOMINAL, "runaway,\nnominal windage", "right"),
                       (bm.RPM_RUNAWAY_LOW, "runaway,\nlow windage", "left")):
        ax.axvline(x, color=INK2, lw=1, ls="--")
        ax.text(x + (-200 if ha == "right" else 200), -0.75, lab, ha=ha, va="bottom", color=INK2, fontsize=11)
    ax.set_ylim(len(rows) - 0.5, -1.1)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Separation speed, rpm")
    ax.set_xlim(0, max(vals) * 1.18)
    fig.subplots_adjust(left=0.3)
    _save(fig, "07_bucket_layouts")


FIGURES = {"run": fig_run, "power": fig_power_flow, "throat": fig_throat, "ratio": fig_ratio, "load": fig_load,
           "gears": fig_gear_pairs, "buckets": fig_buckets}


if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    for n in names:
        FIGURES[n]()
