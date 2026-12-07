"""Station membership, local calendars and accounting rules shared by the three analyses."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[1]
data_dir = root / "data"
raw = root / "work" / "source"
dp = root / "work" / "derived"
tab = root / "results" / "tables"
fig = root / "results" / "figures"
days = pd.date_range("2024-01-01", periods=366, freq="D", name="day")
hours = pd.date_range(days[0], periods=8784, freq="h", name="hour")
sites = ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A9"]
types = ["Taxi", "Bus", "Residential", "Swap", "Truck"]
pairs = dict(zip(types, [sites[:2], sites[2:4], sites[4:6], ["A7"], ["A9"]]))
assert sum(pairs.values(), []) == sites
seed = 20241231


def save(df, name):
    df.to_csv(tab / (name + ".csv"), index=False, float_format="%.10g")


def info(name, obj):
    (dp / (name + ".json")).write_text(json.dumps(obj, indent=2, default=str, allow_nan=False))


def read(n):
    return pd.read_parquet(dp / (n + ".parquet"))


def met():
    return pd.read_csv(dp / "weather_daily.csv", index_col="day", parse_dates=["day"])


def calendar():
    return pd.read_csv(data_dir / "calendar_2024.csv", index_col="day", parse_dates=["day"])


def windows():
    return pd.read_csv(dp / "event_phases.csv", parse_dates=["start", "stop"])


def active():
    return sites.copy()


def tariff_sites():
    return list(pd.read_csv(tab / "A2.csv").query("eligible==1").site)


def modeldays():
    d = days
    for z in windows().query("typhoon==1").itertuples():
        d = d[(d < z.start.floor("D")) | (d >= z.stop.ceil("D"))]
    return d


def panel(a, unit="day", offset=0, kwh=1, minutes=5):
    b = a.copy()
    b["n"] = ((b.e > kwh) & (b.d * 60 > minutes)).astype(int)
    b["energy"] = b.e * b.n
    b["duration"] = b.d * b.n * 60
    b["short"] = 1 - b.n
    b[unit] = (b.t - pd.Timedelta(hours=offset)).dt.floor("D" if unit == "day" else "h")
    idx = days if unit == "day" else hours
    frame = []
    for s, z in b.groupby("site", observed=True):
        if s == "A10" and unit == "day":
            continue
        lim = json.loads((dp / "coverage.json").read_text())[s]
        sel = idx[(idx >= lim[0]) & (idx < lim[1])]
        if offset:
            sel = sel[sel + pd.Timedelta(hours=24 + offset) <= pd.Timestamp(lim[1])]
        m = z.groupby(unit)[["n", "energy", "duration", "short"]].sum().reindex(sel, fill_value=0)
        m["site"] = s
        m["mean"] = m.energy / m.n.replace(0, np.nan)
        m["duration"] /= m.n.replace(0, np.nan)
        frame.append(m.reset_index())
    return pd.concat(frame, ignore_index=True)


def overlaps(t, u, summer=(7, 8, 9)):
    """Integrate tariff indicators across a connection, retaining partial hours."""
    b = pd.date_range("2023-01-01", max(u.max().ceil("D"), pd.Timestamp("2025-01-01")), freq="h")
    m, h = b.month, b.hour
    p = ((h >= 8) & (h < np.where(m.isin(summer), 15, 11))) | ((h >= 18) & (h < 21))
    c = (m.isin([7, 8]) & (h >= 12) & (h < 14)) | (m.isin([1, 12]) & (h >= 19) & (h < 21))

    def f(v, z):
        x = ((v - b[0]) / pd.Timedelta(hours=1)).to_numpy()
        j = x.astype(int)
        return np.r_[0, np.cumsum(z)][j] + (x - j) * z[j]

    for z in [p, c]:
        yield f(u, z) - f(t, z)
