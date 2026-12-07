"""Separate changes in daily charging energy into session counts and energy per session."""

import numpy as np
import pandas as pd
from common import active, info, pairs, read, save
from models import fit, lrc, outcomes, select, wald

p = read("panel_day")
ss = active()
A = {}
allrows = []
for s in ss:
    z, A[s] = fit(select(p, s))
    allrows.append(z)
res = pd.concat(allrows, ignore_index=True)
wide = res.pivot(index=["site", "term"], columns="outcome", values="b")
err = abs(wide.energy - wide.n - wide["mean"]).max()
assert err < 1e-10
save(res, "C1")
rows = []
agg = []
test = []
for k in outcomes:
    estimable = [s for s in ss if (k, "T8") in A[s] and (k, "T7") in A[s]]
    ix = [(s, b) for s in estimable for b in ["T7", "T8"]]
    y = res[res.outcome == k].set_index(["site", "term"]).loc[ix, "b"].to_numpy()
    u = np.column_stack([A[s][k, b] for s, b in ix])
    v = lrc(u)
    R = np.eye(len(ix))
    for band in ["T7", "T8"]:
        W = []
        for name, S in pairs.items():
            S = [s for s in S if s in estimable]
            w = np.mean([R[ix.index((s, band))] for s in S], axis=0)
            W.append(w)
            b = w @ y
            se = np.sqrt(w @ v @ w)
            agg.append([k, name, band, b, b - 1.96 * se, b + 1.96 * se])
        W = np.array(W)
        test.append([k, "All", band, *wald(y, v, W[1:] - W[0])])
    for name, S in pairs.items():
        if not set(S) <= set(estimable) or len(S) < 2:
            continue
        M = np.stack([R[ix.index((S[0], b))] - R[ix.index((S[1], b))] for b in ["T7", "T8"]])
        test.append([k, name, "both", *wald(y, v, M)])
t = pd.DataFrame(test, columns=["outcome", "group", "band", "chi2", "df", "p"])
save(t, "Wald")
ag = pd.DataFrame(agg, columns=["outcome", "group", "term", "b", "lo", "hi"])
save(ag, "type_means")
z = res[res.term.isin(["T7", "T8"])].copy()
z["group"] = z.site.map({s: g for g, S in pairs.items() for s in S})
z["within"] = [
    t.loc[t.outcome.eq(a.outcome) & t.group.eq(a.group), "p"].mean() for a in z.itertuples()
]
z["cross"] = [
    t.set_index(["outcome", "group", "band"]).p[a.outcome, "All", a.term] for a in z.itertuples()
]
save(z, "2")
print("Largest error in the log decomposition:", err)
info(
    "heat_checks",
    dict(
        log_identity_error=err,
        sample_size=int(z.query("term=='T8' and outcome=='energy'").days.sum()),
        lag=7,
    ),
)
