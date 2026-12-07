"""Estimate expected charging activity, warning-phase deviations and recovery times."""

from functools import lru_cache

import numpy as np
import pandas as pd
from common import active, dp, hours, info, pairs, read, save, seed, types, windows

rng = np.random.default_rng(seed + 1)
base = read("panel_hour")
ss = active() + ["A10"]
p = base[base.site.isin(ss)].copy()
phase = windows()
out = ["n", "energy", "short"]
N = len(hours)
obs = {}
pred = {}
alt = {}
cert = []
z = p[p.site == ss[0]].set_index("hour").loc[hours]
clean = z.clean.to_numpy()
bad = np.r_[0, np.cumsum(~clean)]
holiday = z.holiday.to_numpy().astype(bool)
minor = hours.normalize().isin(
    pd.date_range("2024-04-04", "2024-04-06").union(pd.date_range("2024-06-08", "2024-06-10"))
)
cats = [
    z.how.to_numpy(),
    hours.month.to_numpy(),
    z.bin.to_numpy(),
    np.where(holiday, hours.hour + 1, 0),
    np.where(z.makeup_workday, hours.hour + 1, 0),
]


def ipf(y, keep, s, k, variant):
    # PPML score equations are the margins for each of the five categorical factors.
    m = np.full(N, y[keep].mean())
    mus = [(g, np.bincount(g, weights=y * keep)) for g in cats]
    for it in range(2500):
        for g, t in mus:
            a = np.bincount(g, weights=m * keep)
            assert np.all((a > 0) | (t == 0))
            m *= np.divide(t, a, out=np.zeros_like(t), where=a > 0)[g]
        if it % 5 == 0:
            err = max((abs(t - np.bincount(g, weights=m * keep)) / (1 + t)).max() for g, t in mus)
            if err < 1e-8:
                break
    cert.append([s, k, variant, keep.sum(), it + 1, err])
    assert err < (5e-4 if k == "short" or s == "A10" else 1e-6), (s, k, variant, err)
    return m


for s in ss:
    g0 = p[p.site == s].set_index("hour")
    inside = hours.isin(g0.index)
    b = g0.reindex(hours, fill_value=0)
    obs[s] = b[out].to_numpy(float)
    for dic, keep, label in [
        (pred, clean, "main"),
        (alt, clean & (~holiday | minor), "short holidays"),
    ]:
        if s == "A10" and label != "main":
            dic[s] = pred[s].copy()
            continue
        dic[s] = np.array(
            [ipf(obs[s][:, j], keep & inside, s, k, label) for j, k in enumerate(out)]
        ).T
        dic[s][~inside] = 0
for g, S in pairs.items():
    for dic in [obs, pred, alt]:
        dic[g] = sum(dic[s] for s in S if s in ss)
keys = list(obs)
observations = np.stack([obs[k] for k in keys], axis=1)
predictions = np.stack([pred[k] for k in keys], axis=1)
alternatives = np.stack([alt[k] for k in keys], axis=1)


def prefix(d):
    return np.concatenate([d[:1] * 0, d.cumsum(0)])


cum_observed = prefix(observations)
cum_expected = prefix(predictions)
cum_alternative = prefix(alternatives)


def ratio(x, y):
    return np.divide(x, y, where=y > 1e-7, out=np.full_like(x, np.nan, dtype=float))


@lru_cache(None)
def matched_windows(i, n, domain):
    """Find clean windows of equal length that start at the same local hour."""
    if domain == "A10":
        lo, hi = bounds[domain]
    else:
        lo, hi = 0, N
    for h in (60, 90):
        t = i + np.arange(-h, h + 1) * 24
        t = t[(t >= lo) & (t + n <= hi)]
        t = t[bad[t + n] == bad[t]]
        if len(t) >= 40:
            break
    return t


bounds = {}
for s in ["A10"]:
    ix = np.flatnonzero(hours.isin(p.loc[p.site == s, "hour"]))
    bounds[s] = (ix.min(), ix.max() + 1)


def members(g, i, n):
    if g in bounds:
        start_index, stop_index = bounds[g]
        if i < start_index or i + n > stop_index:
            return None
        return g, g
    return g, "all"


def estimate(i, n, g):
    key = members(g, i, n)
    if key is None:
        return None
    name, domain = key
    j = keys.index(name)
    t = matched_windows(i, n, domain)
    ref = (
        ratio(
            cum_observed[t + n, j] - cum_observed[t, j], cum_expected[t + n, j] - cum_expected[t, j]
        )
        - 1
    )
    v = cum_observed[i + n, j] - cum_observed[i, j]
    exp = cum_expected[i + n, j] - cum_expected[i, j]
    dd = ratio(v, exp) - 1
    return v, exp, dd, ratio(v, cum_alternative[i + n, j] - cum_alternative[i, j]) - 1, ref


def quant(x):
    a = x[np.isfinite(x)]
    return np.quantile(a, [0.025, 0.975]) if len(a) else [np.nan, np.nan]


devs = []
timing = []
hol = []
ps = []
tr = []
for w in phase.itertuples():
    start_index = hours.get_loc(w.start)
    stop_index = hours.get_loc(w.stop)
    n = stop_index - start_index
    for g in keys:
        result = estimate(start_index, n, g)
        if result is None:
            continue
        v, expected, val, altval, q = result
        for k, y in enumerate(out):
            th = q[:, k]
            th = th[np.isfinite(th)]
            lo, hi = quant(th)
            devs.append([g, w.event, w.phase, y, n, 1, v[k], expected[k], val[k], len(th), lo, hi])
            if g in types and w.typhoon and y == "energy":
                ps.extend([[g, w.event, w.phase, x] for x in th])
            if w.event == "Bebinca":
                hol.append([g, w.phase, y, val[k], altval[k]])
        if w.phase == "Recovery":
            ok = []
            for i in range(start_index - 24, stop_index - 24):
                block = estimate(i, 24, g)
                if block is None:
                    ok.append([False, False])
                    continue
                a = block[2][:2]
                ql, qh = np.array([quant(z) for z in block[4][:, :2].T]).T
                ok.append((a >= ql) & (a <= qh))
            for k, y in enumerate(out[:2]):
                loc = (
                    np.flatnonzero(
                        np.convolve(np.array(ok)[:, k].astype(int), np.ones(24), mode="valid") == 24
                    )
                    if n >= 24
                    else []
                )
                timing.append([g, w.event, y, n, 1, loc[0] if len(loc) else np.nan])
# Supplementary out-of-sample comparison. Fit both specifications without any of the four eves.
eves = ["04-03", "04-30", "06-07", "09-30"]
e_start = phase.query("event=='Bebinca' and phase=='Preparation'").start.item()
assert phase.query(
    "event=='Bebinca' and phase=='Preparation'"
).stop.item() - e_start == pd.Timedelta(days=1)
hold = np.zeros(N, bool)
eve_ix = {
    day: hours.get_loc(pd.Timestamp("2024-" + day) + pd.Timedelta(hours=e_start.hour))
    for day in eves
}
for start_index in eve_ix.values():
    assert clean[start_index : start_index + 24].all()
    hold[start_index : start_index + 24] = True
assert hold.sum() == 96
for tag, S in [("Taxi", ["A1", "A2"]), ("Truck", ["A9"])]:
    pp, rr = [
        sum(ipf(obs[s][:, 1], mask & (~hold), s, "energy", label) for s in S)
        for mask, label in [
            (clean, "holdout pooled"),
            (clean & (~holiday | minor), "holdout restricted"),
        ]
    ]
    for day, start_index in {"Bebinca eve": hours.get_loc(e_start), **eve_ix}.items():
        sl = slice(start_index, start_index + 24)
        energy = sum(obs[s][sl, 1].sum() for s in S)
        hol.append([tag, day, "energy", energy / pp[sl].sum() - 1, energy / rr[sl].sum() - 1])
save(
    pd.DataFrame(cert, columns="site outcome specification fit_hours iterations error".split()),
    "PPML_checks",
)
d = pd.DataFrame(
    devs,
    columns="group event phase outcome hours complete observed expected d windows lo hi".split(),
)
save(d, "event_deviations")
save(pd.DataFrame(hol, columns="group phase outcome pooled restricted".split()), "C3")
save(pd.DataFrame(ps, columns="group event phase value".split()), "matched_energy")
r = pd.DataFrame(timing, columns="group event outcome followup complete recovery".split())
save(r, "recovery")
rain = d[d.event.str.startswith("R")]
ty = d[~d.event.str.startswith("R")]
R = []
gaps = []
for g in keys:
    for stage in ["Impact", "Recovery"]:
        for k in out:
            f = rain[(rain.group == g) & (rain.outcome == k) & (rain.phase == stage)]
            samples = f.d.dropna().to_numpy()
            if not len(samples):
                continue
            mean = samples.mean()
            lo, hi = np.quantile(
                rng.choice(samples, (1000, len(samples))).mean(axis=1), [0.025, 0.975]
            )
            R.append([g, stage, k, "primary", len(samples), mean, lo, hi])
            if stage == "Impact":
                for w in ty[(ty.group == g) & (ty.outcome == k) & (ty.phase == stage)].itertuples():
                    gaps.append([g, k, "primary", w.event, w.d, mean, w.d - mean])
save(pd.DataFrame(R, columns="group phase outcome sample n d lo hi".split()), "rain")
save(pd.DataFrame(gaps, columns="group outcome sample event d rain difference".split()), "gaps")
r = r[(r.outcome == "energy") & r.group.isin(types)]
a = (
    r[~r.event.str.startswith("R")]
    .pivot(index="group", columns="event", values="recovery")
    .reindex(types)
)
a = a[["Gaemi", "Kong-rey", "Bebinca", "Pulasan"]]
for g, f in r[r.event.str.startswith("R")].groupby("group"):
    med = f.recovery.fillna(f.followup).median()
    a.loc[g, "rain_median"] = med
    a.loc[g, "censored"] = int(f.recovery.fillna(np.inf).median() > med)
    a.loc[g, "rain_confirmed"] = f.recovery.count()
    a.loc[g, "rain_total"] = len(f)
save(a.reset_index(), "3")
x = d[(d.phase == "Impact") & (d.outcome == "short") & d.group.isin(types) & (d.d > d.hi)]
info(
    "event_checks",
    {
        "short_pass": bool(x.group.nunique() >= 2 and x.event.nunique() >= 2),
        "exceedances": x[["group", "event"]].values.tolist(),
        "clean": int(clean.sum()),
    },
)
print(len(d), "event contrasts and", len(cert), "Poisson fit diagnostics")
for w in phase[phase.typhoon == 1].event.unique():
    b = phase[phase.event == w]
    for i in range(hours.get_loc(b.start.min()) - 48, hours.get_loc(b.stop.max())):
        for g in keys:
            result = estimate(i, 1, g)
            if result is None:
                continue
            v, e0, a0, _, q = result
            lo, hi = quant(q[:, 1] + 1)
            tr.append([w, hours[i], g, v[1], e0[1], a0[1] + 1, lo, hi])
pd.DataFrame(tr, columns="event hour group observed expected ratio lo hi".split()).to_parquet(
    dp / "hourly_paths.parquet", compression="zstd"
)
