"""Draw the framework, warning timelines and tariff allocation examples."""

import subprocess
import sys
from pathlib import Path

import numpy as np
from common import fig
from eventplots import eventfigs
from matplotlib.lines import Line2D as Line
from matplotlib.patches import Patch, Rectangle
from plots import blue, finish, grey, ink, label, mainfigs, make


def draw_figure_2():
    script = Path(__file__).with_name("framework.py")
    subprocess.run([sys.executable, "-B", str(script)], cwd=fig, check=True)


def box(a, x, y, w, h, t, fc="#F1F3F4", ec="#ADBAC2", fw="normal", fs=8):
    a.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=0.7))
    a.text(
        x + w / 2,
        y + h / 2,
        t,
        ha="center",
        va="center",
        fontsize=fs,
        linespacing=1.45,
        weight=fw,
        color=ink,
    )


def schematics():
    draw_figure_2()
    f, aa = make(78, 1, 2, gridspec_kw={"width_ratios": [1.17, 1]})
    f.subplots_adjust(left=0.04, right=0.99, top=0.878, bottom=0.208, wspace=0.12)
    a = aa[0]
    a.set(xlim=(0, 100), ylim=(0, 1.16))
    a.set_yticks([])
    a.set_xticks([])
    a.set_ylabel("Charging energy")
    a.set_xlabel("Time", labelpad=8)
    for x, r, t, c in [
        (10, 37, "Preparation", "#E5EFF4"),
        (37, 63, "Impact", "#D0DDE3"),
        (63, 100, "Recovery", "#F1F3F4"),
    ]:
        a.axvspan(x, r, fc=c, ec="none")
        a.text((x + r) / 2, 1.045, t, ha="center", size=7.4)
    x = np.arange(101)
    y = 0.53 + 0.08 * np.sin(x / 6)
    a.plot(x, y, c=grey, dashes=(4, 2))
    a.plot(
        x,
        y
        + 0.3 * np.exp(-(((x - 26) / 9) ** 2))
        - 0.43 * np.exp(-(((x - 51) / 12) ** 2))
        + 0.13 * np.exp(-(((x - 75) / 10) ** 2)),
        c=blue,
        lw=1.35,
    )
    for k, (q, m) in enumerate(
        [(10, "First warning"), (37, "Escalation"), (50, "Landfall"), (63, "Clearance")]
    ):
        a.axvline(q, ymin=0.082 if k != 2 else 0.13, ymax=0.86, c=grey, lw=0.65, ls=":")
        a.text(q, 0.032 if k != 2 else 0.087, m, ha="center", size=7)
    f.legend(
        handles=[
            Line([], [], color=blue, label="Observed"),
            Line([], [], color=grey, ls="--", label="Expected"),
        ],
        ncol=2,
        loc="lower left",
        bbox_to_anchor=(0.082, 0.004),
    )
    label(a, 0, "Illustrative warning timeline", -0.04, 1.13)
    a = aa[1]
    a.axis("off")
    a.set(xlim=(0, 100), ylim=(0, 100))
    label(a, 1, "Warning combinations", 0, 1.13)
    a.text(61, 94, "Citywide rain warning", ha="center", weight="bold")
    for x, t in [(42, "Absent"), (80, "Present")]:
        a.text(x, 83, t, ha="center")
    a.text(2, 38, "Typhoon warning", rotation=90, ha="left", va="center", weight="bold")
    for y, t in [(57, "Absent"), (20, "Present")]:
        a.text(15, y, t, ha="center", va="center")
    for i, t in enumerate(
        ["Ordinary hours", "Separate\nrainstorms", "Gaemi", "Bebinca\nPulasan\nKong-rey"]
    ):
        box(a, 23 + i % 2 * 38, 38 - i // 2 * 37, 37.6, 36.5, t, fc="#F5F6F6", fs=7.7)
    finish(f, 3)
    f, aa = make(64, 1, 3, w=140)
    f.subplots_adjust(left=0.07, right=0.984, top=0.79, bottom=0.347, wspace=0.31)
    for i, a in enumerate(aa):
        a.axvspan(1, 3, fc="#DEE6EA", ec="none")
        a.set(xlim=(0, 4), ylim=(0, 1.28))
        a.set_xticks([0, 1, 3, 4], ["0", "", "", "d"])
        a.set_yticks([0, 1], ["0", "P"])
        a.plot([0, 4], [1, 1], lw=0.65, ls=":", color=grey)
        y = [[0, 1, 0, 0], [1, 0, 1, 1], [0.5, 0.5, 0.5, 0.5]][i]
        a.stairs([y[0], y[1], y[1], y[2]], np.arange(5), baseline=None, color=blue, lw=1.45)
        a.annotate(
            "",
            (1, 1.15),
            (3, 1.15),
            arrowprops={"arrowstyle": "<->", "color": ink, "lw": 0.65, "shrinkA": 0, "shrinkB": 0},
        )
        a.text(
            2,
            1.16,
            "o",
            ha="center",
            va="center",
            bbox={"facecolor": "#DEE6EA", "edgecolor": "none", "pad": 1},
        )
        a.text(
            2,
            -0.155,
            ["E in peak", "0 in peak", "E / 2 in peak"][i],
            ha="center",
            va="center",
            fontsize=7,
        )
        label(a, i, ["Upper bound", "Lower bound", "Uniform allocation"][i], -0.05, 1.35)
    f.text(0.525, 0.166, "Time since connection", ha="center")
    f.legend(
        handles=[
            Patch(color="#DEE6EA", label="Peak period"),
            Line([], [], color=blue, label="Charging power"),
            Line([], [], color=grey, ls=":", label="Power limit P"),
        ],
        loc="lower center",
        ncol=3,
        columnspacing=1.35,
        handlelength=1.15,
        fontsize=7.1,
        bbox_to_anchor=(0.5, 0.01),
    )
    finish(f, 4)


if __name__ == "__main__":
    mainfigs()
    eventfigs()
    schematics()
    print(len(list(fig.glob("Figure_*.pdf"))), "vector figures")
