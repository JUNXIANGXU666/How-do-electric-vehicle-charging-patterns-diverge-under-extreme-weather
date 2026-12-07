"""Propagate feasible tariff-period energy through daily and event comparisons."""

import sys

import numpy as np
import pandas as pd
from common import (
    calendar,
    days,
    dp,
    hours,
    met,
    modeldays,
    overlaps,
    read,
    save,
    seed,
    tab,
    tariff_sites,
    windows,
)
from models import design

use_cplex = "--cplex" in sys.argv
if use_cplex:
    import cplex
rng = np.random.default_rng(seed + 2)
ss = tariff_sites()
s = read("sessions_clean").query("effective and feasible").copy()
s = s[s.site.isin(ss)].reset_index(drop=True)
s["day"] = s.t.dt.normalize()
s["hour"] = s.t.dt.floor("h")
e = s.e.to_numpy()
p = s.p.to_numpy()
d = s.d.to_numpy()
proof = []


def certify(o, lower, upper, tag):
    """Check the analytic endpoints for sessions that cross a tariff boundary."""
    ix = np.flatnonzero((o > 1e-8) & (o < d - 1e-8))
    for left in range(0, len(ix), 10000):
        j = ix[left : left + 10000]
        n = len(j)
        with cplex.Cplex() as c:
            c.set_log_stream(None)
            c.set_warning_stream(None)
            c.set_results_stream(None)
            c.parameters.threads.set(1)
            c.parameters.simplex.tolerances.feasibility.set(1e-8)
            c.variables.add(
                obj=[1.0] * n + [0.0] * n, ub=np.r_[p[j] * o[j], p[j] * (d[j] - o[j])].tolist()
            )
            c.linear_constraints.add(
                lin_expr=[cplex.SparsePair([k, k + n], [1.0, 1.0]) for k in range(n)],
                senses="E" * n,
                rhs=e[j].tolist(),
            )
            for sense, name, truth in [
                (c.objective.sense.minimize, "min", lower),
                (c.objective.sense.maximize, "max", upper),
            ]:
                c.objective.set_sense(sense)
                c.solve()
                assert c.solution.get_status() == c.solution.status.optimal
                diff = max(abs(np.array(c.solution.get_values(0, n - 1)) - truth[j]))
                assert diff < 1e-6
                proof.append(
                    [tag, left, n, name, c.solution.get_status_string(), c.get_version(), diff]
                )


labels = [j + k for j in "pcw" for k in "LCU"]
for o, tag in zip([*overlaps(s.t, s.u), next(overlaps(s.t, s.u, (7, 8)))], ["p", "c", "w"]):
    o = np.clip(o, 0, d)
    lower = np.maximum(0, e - p * (d - o))
    upper = np.minimum(e, p * o)
    a = e * o / d
    assert (lower <= a + 1e-7).all() and (a <= upper + 1e-7).all()
    if use_cplex:
        certify(o, lower, upper, tag)
    s[tag + "L"] = lower
    s[tag + "C"] = a
    s[tag + "U"] = upper
if use_cplex:
    assert len(proof) == 36
    save(
        pd.DataFrame(
            proof, columns="period offset sessions objective status version max_error".split()
        ),
        "CPLEX",
    )
    print(len(proof), "optimal CPLEX solves. Maximum error:", max(x[-1] for x in proof))
else:
    print("Using analytic endpoints for", len(s), "feasible sessions")
    (tab / "CPLEX.csv").unlink(missing_ok=True)
daily = s.groupby(["site", "day"])[["e"] + labels].sum()
daily[labels] = daily[labels].div(daily.e, axis=0)
daily.reset_index().to_parquet(dp / "daily_bounds.parquet", index=False)
s["n"] = 1
hourly = s.groupby(["site", "hour"])[["e", "n"] + labels].sum()
w = met().join(calendar())
phase = windows()
cl = read("panel_hour").query("site=='A1'").set_index("hour").clean
stat = []
events = []
heat = []
grouped = []


def extrema(weights, y):
    """Reverse endpoint choices for observations with negative regression weights."""
    pos = weights.clip(min=0)
    neg = weights.clip(max=0)
    lower = y[:, ::3]
    upper = y[:, 2::3]
    return np.stack(
        [pos @ lower + neg @ upper, weights @ y[:, 1::3], pos @ upper + neg @ lower], axis=-1
    )


def shares(a):
    tot = a.e.sum()
    if tot <= 0:
        return np.full((3, 3), np.nan)
    return (a[labels].sum().values / tot).reshape(3, 3)


def compare(a, b):
    return shares(a) - shares(b)[:, ::-1]


def clock(t, tag):
    return t.month in ((7, 8) if tag == "critical" else (7, 8, 9))


references = {}
matches = []
for row in phase[(phase.typhoon == 1) & (phase.phase != "Recovery")].itertuples():
    for tag in ["peak", "critical"]:
        if tag == "critical" and (row.event != "Gaemi" or row.phase != "Preparation"):
            continue
        hrs = []
        for h0 in pd.date_range(row.start, row.stop, freq="h", inclusive="left"):

            def candidates(radius):
                return [
                    h0 + pd.Timedelta(weeks=n)
                    for n in range(-radius, radius + 1)
                    if n
                    and cl.get(h0 + pd.Timedelta(weeks=n), False)
                    and clock(h0 + pd.Timedelta(weeks=n), tag) == clock(h0, tag)
                ]

            refs = candidates(4)
            if len(refs) < 4:
                refs = candidates(8)
            assert len(refs) > 0
            for q0 in refs:
                matches.append([row.event, row.phase, tag, h0, q0, 1 / len(refs)])
                hrs.append([q0, 1 / len(refs)])
        ref = pd.DataFrame(hrs, columns=["hour", "weight"]).groupby("hour").weight.sum()
        references[row.event, row.phase, tag] = ref
pd.DataFrame(matches, columns="event phase period target control weight".split()).to_parquet(
    dp / "tariff_matches.parquet", compression="zstd", index=False
)
for site in ss:
    y = daily.loc[site].join(w)
    q = y[y.index.isin(modeldays())]
    X = design(q)
    Y = q[labels].to_numpy()
    ix = [X.columns.get_loc("T7"), X.columns.get_loc("T8")]
    h = X.to_numpy()
    # Sample genuine consecutive calendar days, then filter for eligible observations.
    loc = q.index.get_indexer(days)

    def est(g):
        M = h[g]
        wt = np.linalg.pinv(M, rcond=1e-10)[ix]
        if np.linalg.norm(wt @ M - np.eye(h.shape[1])[ix]) > 1e-6:
            return None
        return extrema(wt, Y[g])

    point = est(np.arange(len(X)))
    boot = []
    attempt = 0
    while len(boot) < 999:
        attempt += 1
        j = (rng.integers(0, 360, size=(53, 1)) + np.arange(7)).ravel()[:366]
        ii = loc[j]
        t = est(ii[ii >= 0])
        if t is not None:
            boot.append(t)
        assert attempt < 5000
    lo = np.quantile(np.array(boot)[:, :, :, 0], 0.025, axis=0)
    hi = np.quantile(np.array(boot)[:, :, :, 2], 0.975, axis=0)
    for j, tag in enumerate(["peak", "critical", "workbook"]):
        if tag == "workbook" and site in ["A4", "A9"]:
            continue
        a = q[q.bin == 3]
        stat.append(
            [
                site,
                tag,
                *a[labels[j * 3 : j * 3 + 3]].mean().values,
                float((y[labels[3 * j + 2]] - y[labels[3 * j]]).median()),
            ]
        )
        for k, term in enumerate(["T7", "T8"]):
            heat.append([site, tag, term, *point[k, j], lo[k, j], hi[k, j], attempt])
    z = hourly.loc[site].reindex(hours, fill_value=0)
    for key in ["Preparation", "Impact"]:
        for j, tag in enumerate(["peak", "critical"]):
            if j == 1 and key == "Impact":
                continue
            pool = []
            reference = []
            for row in phase[(phase.phase == key) & (phase.typhoon == 1)].itertuples():
                if j == 1 and row.event != "Gaemi":
                    continue
                hh = pd.date_range(row.start, row.stop, freq="h", inclusive="left")
                base = references[(row.event, key, tag)]
                event = z.loc[hh]
                count = int(event.n.sum())
                refrows = z.loc[base.index].mul(base, axis=0)
                ec = shares(event)[j]
                rc = shares(refrows)[j]
                good = count >= 30 and refrows.e.sum() > 0
                change = ec - rc[::-1] if good else np.full(3, np.nan)
                events.append(
                    [
                        site,
                        tag,
                        row.event,
                        key,
                        count,
                        int(good),
                        *change,
                        *(ec if good else [np.nan] * 3),
                        *rc,
                        len(base),
                    ]
                )
                if good:
                    pool.append(event)
                    reference.append(refrows)
            if pool:
                ag = pd.concat(pool)
                bg = pd.concat(reference)
                assert not set(ag.index) & set(bg.index)
                agg = compare(ag, bg)[j]
                grouped.append([site, tag, key, *agg, len(pool), int(ag.n.sum())])
            else:
                grouped.append([site, tag, key, np.nan, np.nan, np.nan, 0, 0])

h = pd.DataFrame(heat, columns="site period term L C U low95 high95 draws".split())
st = pd.DataFrame(stat, columns="site period L C U width".split())
ev = pd.DataFrame(
    events,
    columns="site period event phase sessions eligible L C U eventL eventC eventU baseL baseC baseU reference_hours".split(),
)
gp = pd.DataFrame(grouped, columns="site period phase L C U events sessions".split())
assert ((h.L <= h.C + 1e-7) & (h.C <= h.U + 1e-7)).all()
assert ev.loc[ev.C.notna(), "sessions"].min() >= 30
assert ev.query("period=='critical'").event.eq("Gaemi").all()
for a, label in [
    (h, "heat_bounds"),
    (st, "reference_bounds"),
    (ev, "event_bounds"),
    (gp, "phase_bounds"),
]:
    save(a, label)
save(
    pd.concat([h.rename(columns={"term": "phase"}), gp, st.assign(phase="Reference")]).query(
        "period=='critical'"
    ),
    "C4",
)
print("Computed heat and warning-phase bounds for", len(ss), "stations")
