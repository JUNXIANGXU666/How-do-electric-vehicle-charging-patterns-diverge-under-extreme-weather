"""Recalculate principal tests, holdout predictions and accounting identities."""

import json
import platform
import sys

import matplotlib
import numpy as np
import pandas as pd
import scipy
import statsmodels
from common import (
    active,
    days,
    dp,
    hours,
    info,
    modeldays,
    read,
    tab,
    tariff_sites,
    windows,
)
from models import design, select

s = read("sessions_clean")
a = read("panel_day")
b = read("panel_hour")
use = active()
t = pd.read_csv(tab / "2.csv")
counts = pd.read_csv(tab / "A2.csv")
assert counts.raw.sum() == 671774
assert (
    counts.raw == counts[["duplicate", "invalid", "outside", "short", "effective"]].sum(axis=1)
).all()
assert ((counts.power <= counts.effective * 0.1) & (counts.site != "A10")).eq(counts.eligible).all()
assert (counts.effective - counts.power).where(counts.eligible == 1).equals(counts.feasible)
assert counts.feasible.sum() == 607805
s = s[s.site.isin(use)]
b = b[b.site.isin(use)]
assert len(use) == 8 and s.effective.sum() == 626305
assert s.loc[s.site.eq("A7"), "p"].eq(2000).all()
excl = json.loads((dp / "excluded_station.json").read_text())
assert (
    excl["valid"] == 8211
    and excl["short"] == 7560
    and excl["effective"] == 651
    and excl["violations"] == 578
)
assert counts.loc[counts.site.eq("A8"), ["power", "feasible"]].isna().all().all()
assert counts.loc[counts.site.eq("A8"), "outside"].item() == 0
assert len(t) == 64 and all(
    "A8" not in set(d.site)
    for d in (s, a, b, t, pd.read_csv(tab / "C1.csv"), pd.read_csv(tab / "C2.csv"))
)
assert not set(["A8", "A10"]) & set(use)
tests = pd.read_csv(tab / "Wald.csv")
assert set(tests.query("band=='both'").group) == {"Taxi", "Bus", "Residential"}
assert (
    len(tests) == 20
    and tests.query("group=='All' and outcome=='energy' and band=='T7'").p.item() > 0.05
)
assert tests.query("group=='All' and outcome=='energy' and band=='T8'").p.item() < 0.001
assert tariff_sites() == ["A1", "A2", "A3", "A4", "A6", "A7", "A9"]
tf = s[s.effective & s.feasible & s.site.isin(tariff_sites())]
assert len(tf) == 607805 and (tf.e <= tf.p * tf.d + 1e-8).all()
assert np.isclose(s[s.effective].e.sum(), b.energy.sum()) and np.isclose(
    a.energy.sum(), b.energy.sum()
)
assert not s.duplicated(["site", "t", "u", "e"]).any()
assert (
    days.difference(modeldays())
    == pd.DatetimeIndex(
        np.concatenate(
            [
                pd.date_range("2024-" + first_day, "2024-" + last_day).values
                for first_day, last_day in [
                    ("07-24", "07-30"),
                    ("09-14", "09-23"),
                    ("10-31", "11-04"),
                ]
            ]
        )
    )
).all()
ev = windows()
assert ev.query("event=='Pulasan' and phase=='Impact'").start.item() == pd.Timestamp(
    "2024-09-19 22:00"
)
assert ev.query("event=='Pulasan' and phase=='Impact'").stop.item() == pd.Timestamp(
    "2024-09-20 12:00"
)
assert ev.query("typhoon==0").event.nunique() == 6
cm = read("tariff_matches")
flags = b.query("site=='A1'").set_index("hour").clean
assert flags.loc[cm.control].all() and not flags.loc[cm.target].any()
assert np.allclose(cm.groupby(["event", "phase", "period", "target"]).weight.sum(), 1)
assert ((cm.target - cm.control).dt.total_seconds().abs() % (7 * 24 * 3600) == 0).all()
assert (cm.target - cm.control).dt.days.abs().max() <= 56
for k, g in cm.groupby("period"):
    summer = [7, 8] if k == "critical" else [7, 8, 9]
    assert (g.target.dt.month.isin(summer) == g.control.dt.month.isin(summer)).all()
    if k == "critical":
        assert g.event.eq("Gaemi").all() and g.phase.eq("Preparation").all()
evb = pd.read_csv(tab / "event_bounds.csv")
assert (evb.C.notna() == (evb.sessions >= 30)).all()
assert set(evb.site) == set(tariff_sites())
for grp in ["Taxi", "Truck"]:
    assert len(pd.read_csv(tab / "C3.csv").query("group==@grp and outcome=='energy'")) == 8
assert (
    pd.read_csv(tab / "PPML_checks.csv")
    .query("specification=='holdout pooled'")
    .fit_hours.eq(flags.sum() - 96)
    .all()
)
for (per, t0), g in cm.groupby(["period", "target"]):
    months = [7, 8] if per == "critical" else [7, 8, 9]

    def allowed(n):
        return {
            t
            for j in range(-n, n + 1)
            if j
            and flags.get(t := t0 + pd.Timedelta(weeks=j), False)
            and (t0.month in months) == (t.month in months)
        }

    ex = allowed(4)
    if len(ex) < 4:
        ex = allowed(8)
    assert set(g.control) == ex
test = []
M = {}
# Form the two independent five-type tests against the truck station.
scores_by_band = {band: {} for band in ("T7", "T8")}
for site in use:
    q = select(a, site)
    X = design(q)
    y = np.log(q.energy)
    # Independent normal equations and calendar kernel calculation.
    wt = np.linalg.solve(X.T @ X, X.T)
    coef = wt @ y.to_numpy()
    i = X.columns.get_loc("T8")
    diff = y - X.to_numpy() @ coef
    for band in scores_by_band:
        idx = X.columns.get_loc(band)
        v_band = np.zeros(366)
        v_band[q.index.dayofyear - 1] = wt[idx] * diff
        scores_by_band[band][site] = (coef[idx], v_band)
    scores = wt[i] * diff
    v = np.zeros(366)
    v[q.index.dayofyear - 1] = scores
    M[site] = (coef[i], v)
    v0 = np.arange(366)
    K = np.maximum(0.0, 1 - np.abs(v0[None, :] - v0[:, None]) / 8)
    se = np.sqrt(v @ K @ v)
    row = t[(t.site == site) & (t.term == "T8") & (t.outcome == "energy")].iloc[0]
    assert max(abs(coef[i] - row.b), abs(se - row.se)) < 1e-8
    test.append([site, coef[i], se])
independent_p = {}
for band, est in scores_by_band.items():
    contrast = []
    mm = []
    for group in [("A1", "A2"), ("A3", "A4"), ("A5", "A6"), ("A7",)]:
        contrast.append(np.mean([est[m][0] for m in group]) - est["A9"][0])
        mm.append(np.mean([est[m][1] for m in group], axis=0) - est["A9"][1])
    contrast = np.asarray(contrast)
    mm = np.array(mm)
    covariance = mm @ K @ mm.T
    stat = contrast @ np.linalg.solve(covariance, contrast)
    independent_p[band] = float(scipy.stats.chi2.sf(stat, 4))
    target = tests.query("group=='All' and outcome=='energy' and band==@band").iloc[0]
    assert (
        target.df == 4
        and abs(target.chi2 - stat) < 1e-7
        and abs(target.p - independent_p[band]) < 1e-9
    )
print("Independent cross-type tests", independent_p)
v = M["A7"][1] - M["A9"][1]
se = np.sqrt(v @ K @ v)
diff = M["A7"][0] - M["A9"][0]
z = pd.read_csv(tab / "event_deviations.csv")
assert "A8" not in set(z.group) and "p" not in z
for key in ["observed", "expected", "d", "lo", "hi"]:
    assert np.allclose(z[z.group == "Swap"][key], z[z.group == "A7"][key], equal_nan=True)
for grp, stage, side in [
    ("Bus", "Preparation", 0),
    ("Bus", "Impact", 1),
    ("A10", "Preparation", 1),
    ("A10", "Impact", 0),
    ("Truck", "Impact", -1),
]:
    q = z.query("event=='Kong-rey' and outcome=='energy' and group==@grp and phase==@stage").iloc[0]
    assert (int(q.d > q.hi) - int(q.d < q.lo)) == side
assert np.allclose(
    (z.observed / z.expected - 1)[z.expected > 1e-6], z.d[z.expected > 1e-6], rtol=1e-6, atol=1e-6
)
solver_version = None
if "--cplex" in sys.argv:
    certificates = pd.read_csv(tab / "CPLEX.csv")
    assert len(certificates) == 36 and certificates.status.eq("optimal").all()
    assert certificates.max_error.max() < 1e-7
    solver_version = certificates.version.iloc[0]
else:
    assert not (tab / "CPLEX.csv").exists()
h = pd.read_csv(tab / "heat_bounds.csv").query("period=='peak'")
assert (h.low95 < 0).all() and (h.high95 > 0).all()
q = read("daily_bounds")
for k in ["p", "c", "w"]:
    assert (q[k + "L"] <= q[k + "C"] + 1e-7).all() and (q[k + "C"] <= q[k + "U"] + 1e-7).all()
assert np.isfinite(q.e).all()


# Independently check the held-out holiday contrasts with Newton updates on a sparse design.
def check_holiday_eves(panel):
    import scipy.sparse as sp

    h = panel.query("site=='A1'").set_index("hour").sort_index()
    H = h.index
    dt = H.normalize()
    assert H.equals(hours)
    month = pd.get_dummies(H.month, drop_first=True, dtype=float).to_numpy()
    temp = pd.get_dummies(h.bin, drop_first=True, dtype=float).to_numpy()
    how = pd.get_dummies(H.dayofweek * 24 + H.hour, dtype=float).to_numpy()
    byhour = pd.get_dummies(H.hour, dtype=float).to_numpy()
    holiday = h.holiday.to_numpy(bool)
    work = h.makeup_workday.to_numpy(bool)
    mat = sp.csr_matrix(
        np.column_stack((how, month, temp, byhour * holiday[:, None], byhour * work[:, None]))
    )
    del month, temp, how, byhour
    ix = {}
    for tag, day in [
        ("Bebinca eve", "09-14"),
        ("04-03", "04-03"),
        ("04-30", "04-30"),
        ("06-07", "06-07"),
        ("09-30", "09-30"),
    ]:
        start = pd.Timestamp("2024-" + day + " 17:00")
        ix[tag] = (H >= start) & (H < start + pd.Timedelta(days=1))
    hold = np.logical_or.reduce(list(ix.values()))
    assert hold.sum() == 120 and h.clean.to_numpy()[hold].sum() == 96
    minor = ((dt >= "2024-04-04") & (dt < "2024-04-07")) | (
        (dt >= "2024-06-08") & (dt < "2024-06-11")
    )
    energy = panel.pivot(index="hour", columns="site", values="energy").loc[H]
    table = pd.read_csv(tab / "C3.csv").query("outcome=='energy'").set_index(["group", "phase"])
    error = []
    for spec in ["pooled", "restricted"]:
        keep = h.clean.to_numpy() & ~hold
        if spec == "restricted":
            keep &= ~holiday | minor
        X = mat[keep]
        calc = {}
        for station in ["A1", "A2", "A9"]:
            y = energy.loc[keep, station].to_numpy()
            theta = np.zeros(X.shape[1])
            theta[:168] = np.log(y.mean())

            def fn(eta):
                return np.sum(np.exp(eta) - y * eta)

            for it in range(65):
                eta = X @ theta
                mu = np.exp(eta)
                score = X.T @ (y - mu)
                if np.max(np.abs(score) / (1 + X.T @ y)) < 1e-9:
                    break
                hessian = (X.T @ X.multiply(mu[:, None])).toarray()
                change = np.linalg.lstsq(hessian, score, rcond=1e-13)[0]
                step = 1.0
                while fn(eta + step * (X @ change)) > fn(eta) + 1e-7 and step > 1e-6:
                    step *= 0.5
                theta += step * change
            calc[station] = np.exp(mat @ theta)
        for g, stations in [("Taxi", ["A1", "A2"]), ("Truck", ["A9"])]:
            for tag, mask in ix.items():
                estimate = (
                    energy.loc[mask, stations].to_numpy().sum()
                    / sum(calc[m][mask].sum() for m in stations)
                    - 1
                )
                error.append(abs(estimate - table.at[(g, tag), spec]))
    print("Independent prediction check", len(error), "comparisons, max. error", max(error))
    assert len(error) == 20 and max(error) < 1e-6
    return float(max(error))


holdout_error = check_holiday_eves(b)
d = dict(
    main_stations=use,
    excluded_diagnostic=excl,
    independent_cross_type_p=independent_p,
    lower_band_equality_p=float(
        tests.query("group=='All' and outcome=='energy' and band=='T7'").p.item()
    ),
    upper_band_equality_p=float(
        tests.query("group=='All' and outcome=='energy' and band=='T8'").p.item()
    ),
    heldout_contrasts=20,
    heldout_max_error=holdout_error,
    gravest_heat_log_points_A7_minus_A9=(
        np.array([diff, diff - 1.96 * se, diff + 1.96 * se]) * 100
    ).tolist(),
    effective_sessions=int(s.effective.sum()),
    tariff_sample=len(tf),
    weather_eligible_days=len(modeldays()),
    matched_hours=len(cm),
    event_minimum=int(evb.loc[evb.eligible == 1, "sessions"].min()),
    dropped_phase_combinations=int((evb.eligible == 0).sum()),
    energy_coefficients=test,
    software=dict(
        python=platform.python_version(),
        numpy=np.__version__,
        pandas=pd.__version__,
        scipy=scipy.__version__,
        statsmodels=statsmodels.__version__,
        matplotlib=matplotlib.__version__,
        cplex=solver_version,
    ),
)
info("verification", d)
print("Independent checks passed for the heat, event and tariff analyses.")
