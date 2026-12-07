"""Construct daily exposure bands from airport maxima and hourly precipitation."""

import numpy as np
import pandas as pd
from common import data_dir, days, dp, hours

a = pd.read_csv(data_dir / "airport_days.csv", parse_dates=["day"], index_col="day")
w = pd.read_csv(data_dir / "precipitation.csv", parse_dates=["hour"], index_col="hour").rename(
    columns={"rain_mm": "rain"}
)
assert a.index.equals(days) and w.index.equals(hours)
assert w.rain.notna().all() and w.rain.ge(0).all()
for airport in ("Hongqiao", "Pudong"):
    assert a[airport + "_n"].between(18, 24).all()
    assert a[airport + "_supplement"].isin([0, 1]).all()
    assert a[airport].notna().all()
assert (a.Hongqiao_supplement | a.Pudong_supplement).sum() == 14
a["temp"] = (a.Hongqiao + a.Pudong) / 2
a["rain"] = w.rain.resample("D").sum().round(8)
a["rbin"] = np.digitize(a.rain, [0.1, 10, 25, 50])
a["bin"] = np.digitize(a.temp, [10, 15, 20, 25, 30, 33, 35, 37])
assert a.temp.ge(35).sum() == 43 and a.temp.ge(37).sum() == 20
w.to_csv(dp / "weather_hourly.csv")
a.to_csv(dp / "weather_daily.csv")
print(len(w), "hourly rainfall values and", len(a), "daily temperatures")
