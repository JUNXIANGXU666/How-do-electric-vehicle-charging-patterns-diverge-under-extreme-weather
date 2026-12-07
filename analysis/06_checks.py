"""Re-estimate heat responses under alternative specifications and permute hot-day labels."""

import numpy as np
import pandas as pd
from common import active, calendar, met, panel, read, save, seed
from models import design, fit, outcomes, select

rng = np.random.default_rng(seed)
p = read("panel_day")
s = read("sessions_clean")
metcal = met().join(calendar())
opts = {
    "main": {},
    "feasible": {},
    "Hongqiao": {"air": "Hongqiao"},
    "Pudong": {"air": "Pudong"},
    "loose": {},
    "tight": {},
    "spline": {"spline": True},
    "PPML": {"poisson": True},
    "service": {},
    "archive": {},
}
data = []
perm = []
for mode, kw in opts.items():
    q = p
    if mode in ["loose", "tight", "service"]:
        opts2 = {
            "loose": dict(kwh=0.5, minutes=3),
            "tight": dict(kwh=2, minutes=10),
            "service": dict(offset=4),
        }
        q = panel(s, **opts2[mode]).join(metcal, on="day")
    if mode == "feasible":
        q = panel(s[s.feasible]).join(metcal, on="day")
    if mode == "archive":
        q = q[(q.Hongqiao_supplement + q.Pudong_supplement) == 0]
    for site in active():
        a = select(q, site)
        if len(a) < 35:
            continue
        z, _ = fit(a, **kw)
        z = z[z.term.isin(["T7", "T8"])].copy()
        z["model"] = mode
        z["exposure_days"] = z.term.map(design(a, kw.get("air", "temp")).sum())
        data.append(z)
        if mode != "main":
            continue
        dep = outcomes
        X = design(a)
        Y = np.log(a[dep].to_numpy())
        ix = [np.where(a.index.month == j)[0] for j in a.index.month.unique()]
        # Jointly permute the two heat labels. Partial out all nuisance columns once.
        h = X[["T7", "T8"]].to_numpy()
        x = X.drop(columns=["T7", "T8"]).to_numpy()
        Q = np.linalg.qr(x)[0]

        def coef(u):
            v = u - Q @ (Q.T @ u)
            return np.linalg.solve(v.T @ v, v.T @ Y)

        obs = coef(h)
        results = []
        for j in range(999):
            zz = h.copy()
            for e in ix:
                if h[e].sum() > 0:
                    zz[e] = h[rng.permutation(e)]
            results.append(coef(zz))
        pv = (1 + (np.abs(results) >= abs(obs)).sum(axis=0)) / 1000
        for i, b in enumerate(["T7", "T8"]):
            for k, y in enumerate(dep):
                perm.append([site, y, b, pv[i, k]])
z = pd.concat(data, ignore_index=True).merge(
    pd.DataFrame(perm, columns="site outcome term permutation_p".split()),
    on=["site", "outcome", "term"],
)
z["direction"] = np.where(z.p > 0.05, 0, np.sign(z.b))
z["changed"] = z.direction != z.groupby(["site", "outcome", "term"]).direction.transform("first")
save(z, "C2")
print(z.model.nunique(), "specifications and 999 within-month permutations per station")
