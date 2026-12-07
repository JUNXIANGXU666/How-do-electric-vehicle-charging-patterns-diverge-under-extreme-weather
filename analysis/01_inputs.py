"""Validate the working-day calendar and the sequence of warning changes."""

import pandas as pd
from common import calendar, data_dir, days, raw, save

cal = calendar()
assert cal.index.equals(days) and list(cal.sum()) == [30, 8] and (cal.sum(axis=1) <= 1).all()
v = pd.read_csv(data_dir / "warnings_2024.csv", parse_dates=["time_bjt"]).sort_values("time_bjt")
assert v.notna().all().all() and not v.duplicated().any()
assert set(v.loc[v.warning_type == "typhoon", "event"]) == {
    "Gaemi",
    "Bebinca",
    "Pulasan",
    "Kong-rey",
}
assert v.time_bjt.dt.year.eq(2024).all() and v.source.str.startswith("https://").all()
assert (
    v.issuer.eq("Shanghai Central Meteorological Observatory").all()
    and v.status.eq("warning").all()
)
assert set(v.action) == {"issue", "upgrade", "downgrade", "withdrawal"}
for _, g in v.groupby(["event", "warning_type"]):
    assert g.action.iloc[0] == "issue" and g.action.iloc[-1] == "withdrawal"
    assert g.time_bjt.is_monotonic_increasing
save(v, "A1")
for name in ["charging session.xlsx", "price.xlsx"]:
    assert (raw / name).is_file()
assert len(v) == 35 and v.event.nunique() == 10
print(len(v), "warning records", v.event.nunique(), "events")
