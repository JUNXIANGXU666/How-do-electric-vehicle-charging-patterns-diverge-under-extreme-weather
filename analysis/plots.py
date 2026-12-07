"""Plot the annual calendar, heat estimates and tariff shares."""

import matplotlib
import numpy as np
import pandas as pd
from common import active, days, fig, met, pairs, tab, tariff_sites, types, windows

matplotlib.use("Agg")
import matplotlib.dates as md
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.lines import Line2D as Line
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

available = {f.name for f in fontManager.ttflist}
family = next(name for name in ("Arial", "Liberation Sans", "DejaVu Sans") if name in available)
plt.rcParams.update(
    {
        "font.family": family,
        "font.size": 8,
        "axes.labelsize": 8,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 7.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.58,
        "xtick.major.width": 0.55,
        "ytick.major.width": 0.55,
        "xtick.major.size": 2.4,
        "ytick.major.size": 2.4,
        "axes.edgecolor": "#555555",
        "axes.axisbelow": True,
        "text.color": "#222222",
        "pdf.fonttype": 42,
        "lines.markersize": 4,
        "lines.linewidth": 1.1,
        "legend.frameon": False,
        "legend.handlelength": 1.7,
        "axes.unicode_minus": True,
        "mathtext.fontset": "custom",
        "mathtext.rm": family,
        "mathtext.it": family + ":italic",
        "mathtext.bf": family + ":bold",
        "mathtext.sf": family,
        "mathtext.fallback": None,
        "figure.facecolor": "white",
    }
)
width = 190
grey = "#7F7F7F"
ink = "#263238"
blue = "#0072B2"
pale = "#E1E8ED"
C = dict(zip(types, ["#E69F00", blue, "#009E73", "#CC79A7", "#D55E00"]))
SS = active()
group = {s: g for g, S in pairs.items() for s in S}
lab = ["Taxi", "Bus", "Residential", "Swap", "Truck A9"]
evt = ["Gaemi", "Kong-rey", "Bebinca", "Pulasan", "Rain"]
ph = ["Preparation", "Impact", "Recovery"]


def T(n):
    return pd.read_csv(tab / (str(n) + ".csv"))


def make(h, n=1, m=1, w=width, **kw):
    return plt.subplots(n, m, figsize=(w / 25.4, h / 25.4), **kw)


def finish(f, k):
    f.savefig(
        fig / ("Figure_" + str(k) + ".pdf"),
        metadata={"Creator": None, "Producer": None, "CreationDate": None},
    )
    plt.close(f)


def grid(a):
    a.grid(axis="y", color="#E3E3E3", lw=0.42)


def label(a, j, txt="", x=0.01, y=0.98):
    a.text(
        x,
        y,
        "(" + chr(j + 97) + ") " + txt,
        transform=a.transAxes,
        fontsize=8,
        ha="left",
        va="top",
        fontweight="bold",
        zorder=10,
    )


def mainfigs():
    f, aa = make(134, 3, 1, sharex=True, gridspec_kw={"height_ratios": [1.05, 0.85, 1.13]})
    f.subplots_adjust(left=0.094, right=0.98, bottom=0.154, top=0.84, hspace=0.20)
    m = met()
    v = windows()
    signals = T("A1").query("warning_type=='typhoon'").copy()
    signals["time_bjt"] = pd.to_datetime(signals.time_bjt)
    for j, a in enumerate(aa):
        for ev, g in signals.groupby("event", sort=False):
            warning_start, warning_end = g.time_bjt.min(), g.time_bjt.max()
            a.axvspan(warning_start, warning_end, color=pale, lw=0, zorder=-2)
            if not j:
                off = {
                    "Gaemi": (0, 8),
                    "Bebinca": (-19, 20),
                    "Pulasan": (18, 8),
                    "Kong-rey": (3, 8),
                }[ev]
                a.annotate(
                    ev,
                    (warning_start + (warning_end - warning_start) / 2, 1),
                    xycoords=("data", "axes fraction"),
                    xytext=off,
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=7,
                    arrowprops={"arrowstyle": "-", "lw": 0.6, "color": grey},
                )
        label(a, j, x=-0.083, y=1.06)
        a.set_xlim(days[0], pd.Timestamp("2025-01-01"))
    a = aa[0]
    a.plot(days, m.temp, color=ink, lw=1)
    a.axhline(35, c=grey, dashes=(3, 2), lw=1)
    a.set_ylim(-2, 45)
    a.set_ylabel("Daily maximum\ntemperature (°C)")
    a.set_yticks([0, 10, 20, 30, 40])
    grid(a)
    f.legend(
        handles=[
            Line([], [], color=ink, label="Airport mean of daily maxima"),
            Line([], [], color=grey, dashes=(3, 2), label="Hot-day threshold (35 °C)"),
            Patch(color=pale, label="Typhoon warning window"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.53, 1),
        ncol=3,
    )
    a = aa[1]
    a.bar(days, m.rain, width=1.1, color="#777777")
    a.set_ylim(0, 160)
    a.set_ylabel("Daily rainfall (mm)")
    grid(a)
    b = v.query("typhoon==0 and phase=='Impact'")
    t = b.start.dt.normalize()
    a.plot(
        t,
        [146] * len(t),
        ls="",
        marker="v",
        mfc=ink,
        mec=ink,
        label="Start of a separate rainstorm",
    )
    a.legend(loc="upper left")
    f.legend(
        handles=[Patch(color=C[g], label=lab[j].replace(" A9", "")) for j, g in enumerate(types)],
        ncol=5,
        loc="lower center",
        bbox_to_anchor=(0.53, -0.001),
    )
    a = aa[2]
    included = T(1).dropna(subset=["days"])
    for j, row in enumerate(included.itertuples()):
        a.barh(
            j,
            (pd.Timestamp(row.cutoff) - pd.Timestamp(row.first)).days + 1,
            left=pd.Timestamp(row.first),
            height=0.6,
            color=C[group.get(row.site, "Truck")],
        )
    a.set_yticks(range(len(included)), included.site)
    a.set_ylim(len(included) - 0.3, -0.7)
    a.set_ylabel("Analysed coverage")
    a.xaxis.set_major_locator(md.MonthLocator(bymonthday=15))
    a.xaxis.set_major_formatter(md.DateFormatter("%b"))
    a.set_xlabel("Month in 2024")
    finish(f, 1)
    t = T("C1").query("outcome=='energy' and term.str.startswith('T')", engine="python")
    f, aa = make(137, 3, 2)
    f.subplots_adjust(left=0.093, right=0.978, top=0.937, bottom=0.092, hspace=0.42, wspace=0.21)
    for j, (a, g) in enumerate(zip(aa.flat, types)):
        for station_index, s in enumerate(pairs[g]):
            if s not in SS:
                continue
            w = t[t.site == s].set_index("term").reindex(["T" + str(i) for i in range(9)]).fillna(0)
            a.errorbar(
                np.arange(9) + ((0.09 if station_index else -0.09) if len(pairs[g]) == 2 else 0),
                w.b * 100,
                yerr=w.se * 196,
                fmt="o-" if not station_index else "^--",
                ms=4,
                mfc=C[g] if not station_index else "white",
                color=C[g],
                lw=1,
                elinewidth=0.8,
                capsize=1.6,
                label=s,
            )
        a.axhline(0, c=grey, lw=0.75)
        a.set_xticks(
            range(9),
            ["<10", "10–15", "15–20", "20–25", "25–30", "30–33", "33–35", "35–37", "≥37"],
            fontsize=6.6,
        )
        a.set_xlim(-0.48, 8.48)
        grid(a)
        a.yaxis.set_major_locator(MaxNLocator(4))
        label(a, j, lab[j], 0.0, 1.20)
        a.legend(loc="lower right", bbox_to_anchor=(1, 1.005), ncol=2, borderaxespad=0)
    a = aa.flat[-1]
    a.axis("off")
    a.set(xlim=(0, 1), ylim=(0, 1))
    a.errorbar(
        [0.28],
        [0.5],
        yerr=0.074,
        fmt="none",
        ecolor=ink,
        elinewidth=0.95,
        capsize=2.8,
        capthick=0.95,
    )
    a.text(0.326, 0.5, "95% confidence interval", fontsize=8.6, ha="left", va="center")
    f.text(0.024, 0.53, "Daily charging energy (log points)", rotation=90, va="center")
    f.text(0.53, 0.012, "Daily maximum temperature (°C)", ha="center")
    finish(f, 5)
    h = T(2).pivot(index=["site", "term"], columns="outcome", values="b") * 100
    f, a = make(87)
    f.subplots_adjust(left=0.098, right=0.982, bottom=0.238, top=0.86)
    for j, s in enumerate(SS):
        for k, term in enumerate(["T7", "T8"]):
            z = h.loc[(s, term)]
            x = j + (k - 0.5) * 0.435
            color = C[group[s]]
            a.bar(x, z.n, 0.31, color=color)
            a.bar(
                x,
                z["mean"],
                0.31,
                bottom=z.n if z.n * z["mean"] >= 0 else 0,
                facecolor="white",
                hatch="////",
                edgecolor=color,
                lw=0.8,
            )
            a.plot(x, z.energy, "D", color="black", ms=4)
    a.axhline(0, color=grey, lw=0.8)
    a.set_xticks(range(len(SS)), SS)
    a.tick_params(axis="x", length=0, pad=16.5)
    a.set_xlim(-0.55, len(SS) - 0.45)
    for j in range(len(SS)):
        for k, band in enumerate(["35–37°C", "≥37°C"]):
            a.text(
                j + (k - 0.5) * 0.435,
                -0.037,
                band,
                fontsize=6.45,
                ha="center",
                va="top",
                transform=a.get_xaxis_transform(),
            )
    a.set_xlabel("Station")
    a.set_ylabel("Daily charging energy (log points)")
    grid(a)
    a.legend(
        handles=[
            Patch(color=grey, label="Session count"),
            Patch(facecolor="white", edgecolor=grey, hatch="////", label="Energy per session"),
            Line([], [], color="black", ls="", marker="D", label="Daily charging energy"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.5, 1.02),
        ncol=3,
    )
    finish(f, 6)
    keys = tariff_sites()
    f, aa = make(99, 1, 2, gridspec_kw={"width_ratios": [1, 2.35]})
    f.subplots_adjust(left=0.085, right=0.984, bottom=0.154, top=0.755, wspace=0.27)
    base = T("reference_bounds").query("period=='peak'").set_index("site")
    hh = T("heat_bounds").query("period=='peak'").set_index(["site", "term"])
    ee = T("phase_bounds").query("period=='peak'").set_index(["site", "phase"])
    marks = ["o", "^", "s", "D"]
    for j, s in enumerate(keys):
        c = C[group[s]]
        z = base.loc[s]
        aa[0].vlines(j, 100 * z.L, 100 * z.U, color=c, lw=1.5)
        aa[0].plot(j, z.C * 100, "P", color=c, ms=4)
        for k, u in enumerate(
            [hh.loc[s, "T7"], hh.loc[s, "T8"], ee.loc[s, "Preparation"], ee.loc[s, "Impact"]]
        ):
            pos = j + 0.19 * (k - 1.5)
            aa[1].vlines(pos, u.L * 100, u.U * 100, color=c, lw=1.3)
            aa[1].plot(pos, 100 * u.C, marks[k], color=c, ms=4)
    for j, a in enumerate(aa):
        a.set_xticks(range(len(keys)), keys)
        a.set_xlim(-0.6, len(keys) - 0.4)
        a.set_xlabel("Station")
        grid(a)
        label(a, j, ["Reference days", "Change from reference value"][j], 0, 1.095)
    aa[0].set_ylabel("Peak-period energy share (%)")
    aa[0].set_ylim(bottom=0)
    aa[1].axhline(0, color=grey, lw=0.8)
    aa[1].set_ylabel("Change (percentage points)")
    handles = [
        Line(
            [], [], marker="P", ls="", color=ink, label="Reference-day share (uniform allocation)"
        ),
        Line(
            [],
            [],
            color=ink,
            lw=1.4,
            marker="|",
            ms=8,
            label="Feasible range (lower to upper bound)",
        ),
    ]
    handles.extend(
        [
            Line([], [], marker=m, ls="", color=ink, label=k)
            for m, k in zip(marks, ["35–37 °C", "≥37 °C", "Preparation", "Impact"])
        ]
    )
    f.legend(handles=handles, ncol=3, loc="upper center", bbox_to_anchor=(0.52, 0.999))
    finish(f, 9)
