"""Station regressions and cross-station tests on daily observations."""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from common import modeldays
from patsy import dmatrix
from scipy.stats import chi2, norm

outcomes = ["energy", "n", "mean", "duration"]
bins = [0, 1, 2, 4, 5, 6, 7, 8]


def design(a, air="temp", spline=False):
    """Use 20–25 °C as the reference and merge sparse bands towards it."""
    m = np.digitize(a[air], [10, 15, 20, 25, 30, 33, 35, 37])
    for k in [0, 1, 2, 8, 7, 6, 5, 4]:
        if (m == k).sum() < 10:
            m[m == k] = k + 1 if k < 3 else k - 1
    f = {f"T{i}": (m == i) for i in bins}
    f.update({f"R{i}": a.rbin == i for i in range(1, 5)})
    f.update({"holiday": a.holiday, "makeup": a.makeup_workday, "constant": np.ones(len(a))})
    f.update({f"D{i}": (a.index.weekday == i) for i in range(1, 7)})
    if not spline:
        f.update({f"M{i}": (a.index.month == i) for i in range(2, 13)})
    else:
        g = dmatrix("cr(x, df=6, constraints='center')-1", {"x": a.index.dayofyear})
        f.update({f"spline{i}": g[:, i] for i in range(6)})
    x = pd.DataFrame(f, index=a.index, dtype=float)
    return x.loc[:, (x != 0).any()]


def lrc(u):
    """Long-run covariance from scores on the complete calendar, with seven lags."""
    v = u.T @ u
    for j in range(1, 8):
        t = u[j:].T @ u[:-j]
        v += (1 - j / 8) * (t + t.T)
    return v


def select(p, s):
    return p[(p.site == s) & (p.n > 0) & p.day.isin(modeldays())].set_index("day").sort_index()


def fit(a, air="temp", spline=False, poisson=False):
    x = design(a, air, spline)
    X = x.to_numpy()
    assert np.linalg.matrix_rank(X) == len(x.columns)
    inf = {}
    rows = []
    for k in outcomes[:2] if poisson else outcomes:
        y = a[k].to_numpy()
        if poisson:
            res = sm.GLM(y, X, family=sm.families.Poisson()).fit(maxiter=150)
            assert res.converged
            b = res.params
            hat = res.fittedvalues
            h = (y - hat)[:, None] * X @ np.linalg.inv((X.T * hat) @ X)
        else:
            res = sm.OLS(np.log(y), X).fit()
            b = res.params
            h = res.resid[:, None] * res.model.pinv_wexog.T
        u = np.zeros((366, len(b)))
        u[a.index.dayofyear - 1] = h
        se = np.sqrt(np.maximum(0, np.diag(lrc(u))))
        for i, name in enumerate(x):
            inf[k, name] = u[:, i]
            rows.append(
                [
                    a.site.iloc[0],
                    k,
                    name,
                    len(y),
                    b[i],
                    se[i],
                    b[i] - 1.96 * se[i],
                    b[i] + 1.96 * se[i],
                    2 * norm.sf(abs(b[i]) / se[i]),
                ]
            )
    return pd.DataFrame(rows, columns="site outcome term days b se lo hi p".split()), inf


def wald(y, v, m):
    z = m @ y
    cov = m @ v @ m.T
    df = np.linalg.matrix_rank(cov)
    assert df == len(z)
    q = float(z @ np.linalg.solve(cov, z))
    return q, df, chi2.sf(q, df)
