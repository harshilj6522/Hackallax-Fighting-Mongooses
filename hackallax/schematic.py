"""System and load-circuit schematic of the evaluation setup, as a two-page PDF.

    python -m hackallax.schematic            # writes docs/schematic.pdf

Numbers are the 19/98, 10 ohm baseline (python -m hackallax.simulate, 2026-12-06).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "schematic.pdf"

INK = "#1f2430"
MUTED = "#5b6270"
AIR = ("#e6f1fb", "#185fa5")
MECH = ("#f1efe8", "#5f5e5a")
ELEC = ("#faeeda", "#854f0b")


def page(title):
    fig = plt.figure(figsize=(11, 8.5))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 110); ax.set_ylim(0, 85); ax.axis("off")
    ax.text(5, 80.5, title, fontsize=16, weight="bold", color=INK, va="center")
    # title block
    ax.add_patch(Rectangle((70, 2), 37, 9, fill=False, lw=0.8, ec=INK))
    ax.plot([70, 107], [6.5, 6.5], lw=0.5, color=INK)
    ax.text(71, 9.2, "Fighting Mongooses, Hackallax", fontsize=9, color=INK, va="center")
    ax.text(71, 7.7, "Compressed-air Pelton wheel on the Baldor 2 hp dyno", fontsize=7.5, color=MUTED, va="center")
    ax.text(71, 4.6, "Baseline 19/98 gears, one 10 ohm load", fontsize=7.5, color=MUTED, va="center")
    ax.text(71, 3.1, "Rev A, 2026-12-06   source: hackallax.schematic", fontsize=7.5, color=MUTED, va="center")
    return fig, ax


def box(ax, x, y, w, h, title, lines, colors):
    fill, edge = colors
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                fc=fill, ec=edge, lw=1.0))
    ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="center", fontsize=10.5, weight="bold", color=edge)
    for i, t in enumerate(lines):
        ax.text(x + w / 2, y + h - 5.4 - 2.6 * i, t, ha="center", va="center", fontsize=8.2, color=INK)


def arrow(ax, p0, p1, label=None, color=INK, off=(0, 1.6)):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=12, lw=1.1, color=color))
    if label:
        ax.text((p0[0] + p1[0]) / 2 + off[0], (p0[1] + p1[1]) / 2 + off[1], label,
                ha="center", va="center", fontsize=7.5, color=MUTED)


def system_page(pdf):
    fig, ax = page("System schematic: tank to scored resistor")
    W, H = 22, 15
    xs = [5, 31, 57, 83]
    # row 1: air path
    y1 = 58
    box(ax, xs[0], y1, W, H, "Air tank", ["15 gal", "225 psig, no compressor"], AIR)
    box(ax, xs[1], y1, W, H, "Regulator", ["120 psig at the tank", "drops out at about 13 s"], AIR)
    box(ax, xs[2], y1, W, H, "Hose + quick-connect", ["1/4 in hose", "5 mm minimum bore"], AIR)
    box(ax, xs[3], y1, W, H, "Nozzle", ["5.0 mm throat, 1/4 NPT plug", "about 78 psig at start"], AIR)
    for i in range(3):
        arrow(ax, (xs[i] + W + 0.6, y1 + H / 2), (xs[i + 1] - 0.6, y1 + H / 2))
    # row 2: mechanical drive (right to left)
    y2 = 33
    box(ax, xs[3], y2, W, H, "Pelton wheel", ["24 bolt-on buckets", "217.5 mm over tips", "182.5 mm x 1/8 in Al disc"], MECH)
    box(ax, xs[2], y2, W, H, "Shaft + bearings", ["8 mm steel, 127 mm", "two 608 (8 x 22 x 7)", "housing + containment band"], MECH)
    box(ax, xs[1], y2, W, H, "19T pinion", ["module 2, +0.25 shift", "43.0 / 34.0 mm tip / root", "on the outer wheel flange"], MECH)
    box(ax, xs[0], y2, W, H, "98T gear", ["module 2, -0.12 shift", "keyed on the dyno spline", "117.26 mm centers, 5.16:1"], MECH)
    arrow(ax, (xs[3] + W / 2, y1 - 0.6), (xs[3] + W / 2, y2 + H + 0.6), "jet, 28.8 g/s, about 2.35 kW", off=(-10.5, 0))
    for i in (3, 2, 1):
        arrow(ax, (xs[i] - 0.6, y2 + H / 2), (xs[i - 1] + W + 0.6, y2 + H / 2))
    ax.text(xs[3] + W / 2, y2 - 2.6, "947 W at 6,256 rpm", ha="center", fontsize=7.5, color=MUTED)
    # row 3: electrical
    y3 = 12
    box(ax, xs[0], y3, W, H, "Baldor 2 hp dyno", ["Ke 0.0715 V/rpm, Rw 0.494 ohm", "1,213 rpm, E about 87 V"], ELEC)
    box(ax, xs[1], y3, W, H, "Load resistor", ["one 10 ohm, 1 kW"], ELEC)
    box(ax, xs[2], y3 + 0, W + 9, H, "Score", ["P = V^2 / R into the 10 ohm", "447 W average over 30 s", "683 W best 1 s (83 V, 8.3 A)"], ELEC)
    arrow(ax, (xs[0] + W / 2, y2 - 0.6), (xs[0] + W / 2, y3 + H + 0.6))
    arrow(ax, (xs[0] + W + 0.6, y3 + H / 2), (xs[1] - 0.6, y3 + H / 2))
    arrow(ax, (xs[1] + W + 0.6, y3 + H / 2), (xs[2] - 0.6, y3 + H / 2))
    # legend
    for i, (name, c) in enumerate((("Air path", AIR), ("Mechanical drive", MECH), ("Electrical", ELEC))):
        ax.add_patch(Rectangle((5 + 22 * i, 76), 2.2, 1.8, fc=c[0], ec=c[1], lw=0.8))
        ax.text(8 + 22 * i, 76.9, name, fontsize=8, color=INK, va="center")
    pdf.savefig(fig); plt.close(fig)


def resistor(ax, x, y, w, h, color):
    ax.add_patch(Rectangle((x, y), w, h, fc="white", ec=color, lw=1.4))


def circuit_page(pdf):
    fig, ax = page("Load circuit: Baldor armature into one 10 ohm resistor")
    lw = 1.3
    top, bot = 62, 22
    # armature container
    ax.add_patch(FancyBboxPatch((8, 17), 34, 52, boxstyle="round,pad=0.4,rounding_size=1.5",
                                fill=False, ec=MUTED, lw=0.8, ls=(0, (4, 3))))
    ax.text(10, 66.5, "Baldor 2 hp armature (dyno motor as generator)", fontsize=9, color=INK)
    # source
    ax.add_patch(Circle((20, 42), 5, fill=False, ec=INK, lw=lw))
    ax.text(20, 43.2, "E", ha="center", va="center", fontsize=12, weight="bold", color=INK)
    ax.text(21.6, 45.6, "+", ha="center", va="center", fontsize=8, color=MUTED)
    ax.text(26.5, 43.5, "E = Ke x w", fontsize=8.5, color=INK)
    ax.text(26.5, 41, "Ke = 0.682 V s/rad", fontsize=7.5, color=MUTED)
    ax.text(26.5, 38.8, "(0.0715 V/rpm)", fontsize=7.5, color=MUTED)
    ax.plot([20, 20], [47, top], color=INK, lw=lw)
    ax.plot([20, 28], [top, top], color=INK, lw=lw)
    resistor(ax, 28, top - 1.5, 8, 3, MUTED)
    ax.text(32, top - 4.5, "Rw 0.494 ohm", ha="center", fontsize=8, color=INK)
    ax.plot([36, 66], [top, top], color=INK, lw=lw)
    ax.plot([20, 20], [37, bot], color=INK, lw=lw)
    ax.plot([20, 48], [bot, bot], color=INK, lw=lw)
    for x, y, t in ((42, top, "A1"), (42, bot, "A2")):
        ax.add_patch(Circle((x, y), 0.6, color=INK))
        ax.text(x + 1, y + 1.6, t, fontsize=8, color=INK)
    # shunt
    resistor(ax, 48, bot - 1.2, 8, 2.4, ELEC[1])
    ax.text(52, bot - 4.5, "current shunt", ha="center", fontsize=8, color=INK)
    ax.text(52, bot - 7, "to logger", ha="center", fontsize=7.5, color=MUTED)
    ax.plot([56, 66], [bot, bot], color=INK, lw=lw)
    # load
    ax.plot([66, 66], [top, 50], color=INK, lw=lw)
    resistor(ax, 63.5, 34, 5, 16, ELEC[1])
    ax.plot([66, 66], [34, bot], color=INK, lw=lw)
    ax.text(71, 44, "RL = 10 ohm", fontsize=10.5, weight="bold", color=ELEC[1])
    ax.text(71, 41.2, "1 kW, bolted lugs", fontsize=8, color=INK)
    for y in (top, bot):
        ax.add_patch(Circle((66, y), 0.6, color=INK))
    # voltmeter
    ax.plot([66, 92], [top, top], color=INK, lw=lw)
    ax.plot([92, 92], [top, 46], color=INK, lw=lw)
    ax.add_patch(Circle((92, 42), 4, fill=False, ec=INK, lw=lw))
    ax.text(92, 42, "V", ha="center", va="center", fontsize=12, weight="bold", color=INK)
    ax.plot([92, 92], [38, bot], color=INK, lw=lw)
    ax.plot([66, 92], [bot, bot], color=INK, lw=lw)
    ax.text(97, 44, "divider to logger", fontsize=8, color=INK)
    # run point table
    rows = [("Generator speed", "1,213 rpm (wheel 6,256 rpm, 5.16:1)"),
            ("E", "0.0715 x 1,213 = about 87 V"),
            ("I = E / (Rw + RL)", "87 / 10.49 = about 8.3 A (10 A rated)"),
            ("V across RL", "about 83 V"),
            ("P in RL", "about 683 W best 1 s, 447 W 30 s average"),
            ("Winding loss", "I^2 Rw = about 34 W (95% electrical efficiency)"),
            ("Open circuit, load lost", "about 270 V, wheel runaway in under 1 s")]
    ax.text(8, 13.5, "Run point (simulate, 19/98, nominal windage)", fontsize=9, weight="bold", color=INK)
    for i, (a, b) in enumerate(rows):
        y = 11 - 1.45 * i
        ax.text(8, y, a, fontsize=7.6, color=MUTED)
        ax.text(27, y, b, fontsize=7.6, color=INK)
    pdf.savefig(fig); plt.close(fig)


def main():
    OUT.parent.mkdir(exist_ok=True)
    with PdfPages(OUT) as pdf:
        system_page(pdf)
        circuit_page(pdf)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
