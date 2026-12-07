"""Align sessions with warning phases and form station-day and station-hour panels."""

import pandas as pd
from common import active, calendar, dp, hours, met, modeldays, panel, read, save, tab

v = pd.read_csv(tab / "A1.csv", parse_dates=["time_bjt"])
groups = list(v.groupby("event", sort=False))
ph = []
for i, (name, z) in enumerate(groups):
    storm = (z.warning_type == "typhoon").any()
    start = z.time_bjt.min().ceil("h")
    eligible = ((z.warning_type == "typhoon") & z.colour.isin(["orange", "red"])) | (
        (z.warning_type == "rain") & z.colour.isin(["yellow", "orange", "red"])
    )
    if not storm:
        start = z.loc[eligible, "time_bjt"].min().ceil("h")
    triggers = list(z.loc[eligible, "time_bjt"])
    landfall = {"Bebinca": "09-16 07:30", "Pulasan": "09-19 21:45"}
    if name in landfall:
        triggers.append(pd.Timestamp("2024-" + landfall[name]))
    impact = min(triggers).ceil("h") if triggers else pd.NaT
    end = z.loc[z.action == "withdrawal", "time_bjt"].max().ceil("h")
    assert pd.notna(end) and end > start
    stop = end + pd.Timedelta(hours=72)
    if i + 1 < len(groups):
        nxt = groups[i + 1][1]
        nxt = nxt[(nxt.warning_type == "typhoon") | nxt.colour.isin(["yellow", "orange", "red"])]
        stop = min(stop, nxt.time_bjt.min().ceil("h"))
    if pd.isna(impact):
        impact = end
    for phase, phase_start, phase_end in [
        ("Preparation", start, impact),
        ("Impact", impact, end),
        ("Recovery", end, stop),
    ]:
        if phase_start < phase_end:
            ph.append([name, int(storm), phase, phase_start, phase_end, 1])
f = pd.DataFrame(ph, columns=["event", "typhoon", "phase", "start", "stop", "complete"])
h = pd.read_csv(dp / "weather_hourly.csv", index_col=0, parse_dates=[0])
h["clean"] = True
h["phase"] = "Ordinary"
h["event"] = "None"
for row in f.itertuples():
    ix = (hours >= row.start) & (hours < row.stop)
    h.loc[ix, ["phase", "event"]] = [row.phase, row.event]
    h.loc[ix, "clean"] = False
    if not row.typhoon and row.phase == "Impact":
        h.loc[(hours >= row.start - pd.Timedelta(hours=24)) & (hours < row.start), "clean"] = False
    f.loc[row.Index, "rain_mm"] = h.loc[ix, "rain"].sum()
f.to_csv(dp / "event_phases.csv", index=False)
s = read("sessions_clean")
d = met().join(calendar())
a = panel(s).join(d, on="day")
b = panel(s, "hour").join(h, on="hour")
b["day"] = b.hour.dt.normalize()
b = b.join(d.drop(columns=["rain", "Pudong", "Hongqiao"]), on="day")
b["how"] = b.hour.dt.dayofweek * 24 + b.hour.dt.hour
b["hod"] = b.hour.dt.hour
for name, p in [("panel_day", a), ("panel_hour", b)]:
    p.to_parquet(dp / (name + ".parquet"), compression="zstd", index=False)
assert a.n.sum() == b[b.site != "A10"].n.sum() == s[s.site != "A10"].effective.sum()
t = d.bin.value_counts().sort_index().to_frame("annual")
t["eligible"] = d.loc[modeldays()].bin.value_counts()
for site in active():
    t[site] = a.loc[(a.site == site) & (a.n > 0) & a.day.isin(modeldays()), "bin"].value_counts()
save(t.reset_index(), "B1")
print(len(modeldays()), "eligible dates,", h.clean.sum(), "clean hours per full-year station")
