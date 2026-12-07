"""Reconcile measured connections and identify sessions suitable for tariff bounds."""

import numpy as np
import openpyxl
import pandas as pd
from common import dp, info, overlaps, raw, save, sites

w = openpyxl.load_workbook(raw / "charging session.xlsx", data_only=True, read_only=True)
v = openpyxl.load_workbook(raw / "price.xlsx", data_only=True, read_only=True)
meta = []
audit = []
parts = []
cover = {}
width = []
schedules = []
for row in list(w.worksheets[0].values)[1:]:
    typ, s, rated, _, cap, eq, pr = row
    if s is None:
        continue
    p = min(rated, cap) if cap and cap > 0 else rated
    work = pd.DataFrame(list(v[s].values)[1:])
    work[0] = work[0].ffill().astype(int)
    rates = work.iloc[:, 2]
    price = "Free" if rates.isna().all() else ("Flat" if rates.nunique() == 1 else "TOU")
    for m, g in work.groupby(0):
        peak = g.loc[g[1].str.startswith("Peak("), 1].item()
        sharp = g.loc[g[1].str.startswith("Sharp("), 1].tolist()
        assert peak == "Peak(08:00-%s:00,18:00-21:00)" % ("15" if m in [7, 8] else "11")
        assert sharp == (
            ["Sharp(12:00-14:00)"]
            if m in [7, 8]
            else ["Sharp(19:00-21:00)"]
            if m in [1, 12]
            else []
        )
        schedules.append(
            [
                s,
                m,
                price,
                peak,
                " ".join(sharp),
                int(peak.split("-")[1][:2]),
                15 if m in [7, 8, 9] else 11,
            ]
        )
    b = pd.DataFrame(
        w[s].iter_rows(min_row=2, max_col=3, values_only=True), columns=["t", "u", "e"]
    ).dropna(how="all")
    count = len(b)
    b = b.drop_duplicates().copy()
    dup = count - len(b)
    for key in ["t", "u"]:
        b[key] = pd.to_datetime(b[key], errors="coerce", format="mixed")
    b.e = pd.to_numeric(b.e, errors="coerce")
    b["d"] = (b.u - b.t).dt.total_seconds() / 3600
    orig = b.t.dt.normalize()
    assert orig.dropna().dt.year.eq(2024).all()
    bad = b.d.isna() | b.e.isna() | (b.d <= 0) | (b.e < 0)
    b = b[~bad].copy()
    b["site"] = s
    b["p"] = p
    b["effective"] = (b.e > 1) & (b.d > 5 / 60)
    b["feasible"] = b.e <= p * b.d + 1e-8
    stop = pd.Timestamp("2025-01-01")
    start = orig.min()
    if s == "A10":
        start = pd.Timestamp("2024-10-01")
    if s != "A8":
        cover[s] = [str(t.date()) for t in (start, stop)]
    outside = (b.t < start) | (b.t >= stop)
    b = b[~outside].copy()
    eff = b[b.effective]
    a = eff[eff.feasible].copy()
    failures = len(eff) - len(a)
    ok = int(s in sites and failures <= 0.10 * len(eff))
    if s == "A8":
        assert outside.sum() == 0
        info(
            "excluded_station",
            dict(
                station=s,
                valid=len(b),
                short=int((~b.effective).sum()),
                effective=len(eff),
                violations=failures,
                short_pct=100 * (~b.effective).mean(),
                violations_pct=100 * failures / len(eff),
            ),
        )
    audit.append(
        [
            s,
            count,
            dup,
            bad.sum(),
            outside.sum(),
            (~b.effective).sum(),
            len(eff),
            failures if s != "A8" else np.nan,
            len(a) if ok else np.nan,
            ok,
        ]
    )
    meta.append(
        [
            s,
            typ,
            eq,
            rated,
            cap,
            p,
            price,
            count,
            (stop - start).days,
            start.date(),
            orig.max().date(),
            (stop - pd.Timedelta(days=1)).date(),
            len(eff),
        ]
    )
    if s == "A8":
        for k in (8, 11, 12):
            meta[-1][k] = np.nan
        continue
    parts.append(b)
    if ok:
        o = next(overlaps(a.t, a.u)).clip(0, a.d)
        a["width"] = np.minimum(a.e, p * o) - np.maximum(0, a.e - p * (a.d - o))
        g = a.groupby(a.t.dt.normalize())[["width", "e"]].sum()
        width.append([s, len(g), float((g.width / g.e).median())])
w.close()
v.close()
save(
    pd.DataFrame(
        schedules,
        columns="site month price workbook_peak workbook_sharp end_workbook end_city".split(),
    ),
    "tariff_calendar",
)
save(
    pd.DataFrame(
        meta,
        columns="site type device rated capacity power price raw days first last cutoff effective".split(),
    ),
    "1",
)
a = pd.DataFrame(
    audit,
    columns="site raw duplicate invalid outside short effective power feasible eligible".split(),
)
assert (a.raw == a.iloc[:, 2:7].sum(axis=1)).all()
assert a.loc[a.site.isin(sites), "effective"].sum() == 626305 and a.feasible.sum() == 607805
assert (
    a.effective[a.eligible == 1] == (a.power + a.feasible)[a.eligible == 1]
).all() and a.raw.sum() == 671774
save(a, "A2")
info("coverage", cover)
s = pd.concat(parts, ignore_index=True)
s.to_parquet(dp / "sessions_clean.parquet", index=False, compression="zstd")
pd.DataFrame(width, columns=["site", "days", "median"]).to_csv(dp / "bound_width.csv", index=False)
print(
    int(a.raw.sum()),
    "raw records,",
    int(a.loc[a.site.isin(sites), "effective"].sum()),
    "effective sessions,",
    int(a.feasible.sum()),
    "feasible sessions in the tariff sample",
)
