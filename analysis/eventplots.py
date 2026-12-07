"""Plot phase estimates, hourly trajectories and clean-window distributions."""

import matplotlib.dates as md
import numpy as np
import pandas as pd
from common import read, types, windows
from matplotlib.lines import Line2D as Line
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator
from plots import (
    SS,
    C,
    T,
    blue,
    evt,
    finish,
    grey,
    group,
    ink,
    lab,
    label,
    make,
    pale,
    ph,
)


def eventfigs():
    v = windows()
    f, aa = make(186, 3, 3)
    f.subplots_adjust(top=0.891, bottom=0.074, left=0.129, right=0.985, hspace=0.31, wspace=0.16)
    z = T("event_deviations")
    rain = T("rain").query("sample=='primary'").assign(event="Rain")
    d = pd.concat([z, rain]).set_index(["group", "event", "phase", "outcome"])
    marks = ["o", "s", "^", "D", "X"]
    for k, metric in enumerate(["energy", "n", "short"]):
        for j, phase in enumerate(ph):
            a = aa[k, j]
            a.axvline(0, c=grey, lw=0.8)
            for i, g in enumerate(types):
                for event_index, event in enumerate(evt):
                    ix = (g, event, phase, metric)
                    if ix not in d.index:
                        continue
                    h = d.loc[ix]
                    yy = 4 - i + (2 - event_index) * 0.158
                    a.plot(
                        [h.lo * 100, h.hi * 100],
                        [yy, yy],
                        c=grey if event != "Rain" else ink,
                        lw=1.1 if event != "Rain" else 1.25,
                        ls="-" if event != "Rain" else (0, (2, 1)),
                        solid_capstyle="round",
                    )
                    a.plot(
                        h.d * 100,
                        yy,
                        marker=marks[event_index],
                        ms=4,
                        c=C[g],
                        ls="",
                        mec=ink,
                        mew=0.3,
                    )
                if i < 4:
                    a.axhline(3.5 - i, c="#E5E5E5", lw=0.45)
            a.set_yticks(range(4, -1, -1), lab if j == 0 else [""] * 5)
            a.set_ylim(-0.55, 4.55)
            a.spines["left"].set_visible(False)
            a.tick_params(axis="y", length=0)
            if k < 2:
                lim = [108, 112, 32][j]
                a.set_xlim(-lim, lim)
                a.set_xticks((np.array([-1, -0.5, 0, 0.5, 1]) * [100, 100, 30][j]).astype(int))
            else:
                a.set_xscale("symlog", linthresh=100)
                a.set_xlim(-120, 2600)
                a.set_xticks([-100, 0, 100, 500, 2000], ["−100", "0", "100", "500", "2,000"])
                a.minorticks_off()
            label(a, k * 3 + j, phase, 0, 1.105)
            if j == 0:
                a.set_ylabel(
                    ["Energy (%)", "Session count (%)", "Short sessions (%)"][k], labelpad=5
                )
    f.legend(
        handles=[
            Line([], [], marker=m, ls="", color=ink, label=y)
            for y, m in zip(["Gaemi", "Kong-rey", "Bebinca", "Pulasan", "Rainstorm mean"], marks)
        ]
        + [
            Line([], [], color=grey, label="95% reference interval"),
            Line(
                [], [], color=ink, ls=(0, (2, 1)), label="95% bootstrap interval for rainstorm mean"
            ),
        ],
        ncol=4,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.999),
    )
    f.text(0.55, 0.017, "Deviation from the expected value (%)", ha="center")
    finish(f, 7)
    df = read("hourly_paths")
    fr = df.drop_duplicates(["group", "hour"]).sort_values("hour")

    def window(ev):
        w = v[v.event.isin(ev)]
        return w.start.min() - pd.Timedelta(hours=48), w.stop.max()

    def path(a, g, left, right, small=False):
        b = fr[(fr.group == g) & (fr.hour >= left) & (fr.hour < right)]
        cc = C[group[g]] if g in group else C[g]
        if b.empty:
            a.set_xlim(left, right)
            a.set_yticks([])
            a.text(
                0.5, 0.5, "No record", ha="center", va="center", transform=a.transAxes, color=grey
            )
            return
        if left.month == 9 and left.day < 18:
            a.axvspan(
                pd.Timestamp("2024-09-15"),
                pd.Timestamp("2024-09-18"),
                color="#F0F0F0",
                lw=0,
                zorder=-3,
            )
        xx = b.hour.to_numpy()
        a.fill_between(xx, b.lo.to_numpy(), b.hi.to_numpy(), color="#D5DADD", lw=0)
        a.plot(xx, b.ratio, color=cc, lw=0.85 if small else 1)
        a.set_xlim(left, right)
        # A common log(1+x) scale retains zeros and high ratios without truncation.
        a.set_yscale("function", functions=(lambda y: np.log1p(np.maximum(y, -0.9)), np.expm1))
        u = np.nanmax(b[["hi", "ratio"]].to_numpy())
        mx = max(3.25, u * 1.05)
        a.set_ylim(0, mx)
        ticks = [0, 1, 3] + [q for q in [8, 20, 60, 180, 500] if q <= mx]
        if small and len(ticks) > 4:
            ticks = ticks[::2]
        a.set_yticks(ticks)
        a.yaxis.set_major_formatter(FuncFormatter(lambda x, p: str(int(x))))
        a.minorticks_off()
        for event in evt[:4]:
            w = v[v.event == event]
            for x, c, ls in [(w.start.min(), ink, "--"), (w.stop.iloc[-2], grey, ":")]:
                if left <= x < right:
                    a.axvline(x, c=c, ls=ls, lw=0.9)

        for x in pd.to_datetime(["2024-09-16 07:30", "2024-09-19 21:45"]):
            if left <= x < right:
                a.axvline(x, c=ink, lw=0.8)

    f, aa = make(155, 5, 2, sharex="col", gridspec_kw={"width_ratios": [1, 1.53]})
    f.subplots_adjust(left=0.16, right=0.982, top=0.921, bottom=0.165, wspace=0.138, hspace=0.25)
    for j, events in enumerate([["Kong-rey"], ["Bebinca", "Pulasan"]]):
        window_start, r = window(events)
        for k, g in enumerate(types):
            a = aa[k, j]
            path(a, g, window_start, r)
            if j == 0:
                a.set_ylabel(lab[k], rotation=0, ha="right", va="center", labelpad=6, fontsize=7.2)
        dt = pd.date_range(window_start.ceil("D"), r.floor("D"), freq="D" if j == 0 else "2D")
        a.set_xticks(dt)
        a.xaxis.set_major_formatter(md.DateFormatter("%d %b"))
        f.text(
            [0.156, 0.515][j],
            0.964,
            ["(a)  Typhoon Kong-rey", "(b)  Typhoon Bebinca and Typhoon Pulasan"][j],
            weight="bold",
        )
    f.text(0.56, 0.101, "Local date in 2024", ha="center")
    legends = [
        Line([], [], c=grey, label="Observed / expected energy"),
        Patch(color="#D5DADD", label="95% reference interval from matched clean windows"),
        Patch(facecolor="#F0F0F0", ec="#CCCCCC", label="Mid-Autumn Festival"),
        Line([], [], c=ink, ls="--", label="First warning"),
        Line([], [], c=grey, ls=":", label="Clearance"),
        Line([], [], c=ink, label="Landfall"),
    ]
    f.legend(
        handles=legends,
        ncol=3,
        loc="lower center",
        bbox_to_anchor=(0.52, 0.001),
        columnspacing=1.3,
        fontsize=7.1,
    )
    f.text(0.016, 0.52, "Observed / expected energy", rotation=90, va="center")
    finish(f, 8)
    f, aa = make(178, len(SS), 4, sharex="col")
    f.subplots_adjust(left=0.105, right=0.987, bottom=0.139, top=0.939, hspace=0.375, wspace=0.285)
    for j, event in enumerate(evt[:4]):
        window_start, r = window([event])
        w = v[v.event == event]
        first = w.start.min()
        for i, g in enumerate(SS):
            a = aa[i, j]
            path(a, g, window_start, r, small=True)
            ix = np.arange(-48, (r - first) / pd.Timedelta(hours=1), 48, dtype=int)
            a.set_xticks(first + pd.to_timedelta(ix, unit="h"), [str(t) for t in ix])
            if j == 0:
                a.set_ylabel(g, rotation=0, labelpad=7, ha="right", va="center")
            if not i:
                label(a, j, event, 0, 1.46)
    f.text(0.535, 0.084, "Hours from the first typhoon warning", ha="center")
    f.text(0.017, 0.54, "Observed / expected energy", rotation=90, va="center")
    f.legend(
        handles=legends,
        loc="lower center",
        ncol=3,
        columnspacing=1.3,
        fontsize=7.1,
        bbox_to_anchor=(0.52, 0.0),
    )
    finish(f, "C1")
    f, aa = make(153, 4, 3)
    f.subplots_adjust(left=0.145, right=0.979, bottom=0.151, top=0.935, hspace=0.56, wspace=0.23)
    q = T("matched_energy")
    for j, event in enumerate(evt[:4]):
        for i, stage in enumerate(ph):
            a = aa[j, i]
            b = q[(q.event == event) & (q.phase == stage)]
            if i == 0:
                a.set_ylabel(event, labelpad=5)
            label(a, j * 3 + i, stage, 0, 1.27)
            if b.empty:
                a.axis("off")
                a.text(0.5, 0.5, "No impact phase", ha="center", va="center", transform=a.transAxes)
                continue
            a.axvline(0, lw=0.7, c=grey)
            names = types
            for k, g in enumerate(names):
                u = b[b.group == g].value.values * 100
                if not len(u):
                    a.text(
                        0.52,
                        4 - k,
                        "No record",
                        fontsize=6,
                        color=grey,
                        transform=a.get_yaxis_transform(),
                        ha="center",
                        va="center",
                    )
                    continue
                lo, lq, mid, uq, hi = np.percentile(u, [2.5, 25, 50, 75, 97.5])
                a.bxp(
                    [dict(whislo=lo, q1=lq, med=mid, q3=uq, whishi=hi, fliers=[])],
                    positions=[4 - k],
                    widths=0.56,
                    showfliers=False,
                    vert=False,
                    patch_artist=True,
                    boxprops={"facecolor": pale, "edgecolor": grey, "lw": 0.65},
                    medianprops={"color": ink, "lw": 0.95},
                    capprops={"color": grey},
                    whiskerprops={"color": grey},
                )
                a.plot(100 * d.loc[(g, event, stage, "energy"), "d"], 4 - k, "o", color=C[g], ms=4)
            a.set_yticks([4, 3, 2, 1, 0], lab if i == 0 else [""] * 5)
            a.set_ylim(-0.6, 4.6)
            a.xaxis.set_major_locator(MaxNLocator(4))
            a.tick_params(axis="y", length=0)
    f.text(0.55, 0.085, "Deviation in charging energy (%)", ha="center")
    f.legend(
        handles=[
            Patch(facecolor=pale, edgecolor=grey, label="Box, middle 50%"),
            Line([], [], marker="|", ms=8, mew=1.2, ls="", c=ink, label="Median"),
            Line([], [], marker="|", c=grey, label="Whiskers, central 95%"),
            Line(
                [], [], marker="o", ls="", c=blue, label="Event deviation (colour by station type)"
            ),
        ],
        loc="lower center",
        ncol=4,
        fontsize=7.0,
        columnspacing=1.25,
        handlelength=1.5,
        bbox_to_anchor=(0.52, 0.009),
    )
    finish(f, "C2")
