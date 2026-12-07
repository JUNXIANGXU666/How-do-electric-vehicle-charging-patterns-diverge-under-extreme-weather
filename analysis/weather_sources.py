"""Compare the 2024 weather inputs against a fresh reading of the source archives."""

import json
from io import BytesIO
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
from common import data_dir, days, hours

STATIONS = {"Hongqiao": ("58367099999", "ZSSS"), "Pudong": ("58321199999", "ZSPD")}
NOAA = "https://noaa-global-hourly-pds.s3.amazonaws.com/{year}/{station}.csv"
IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=ZSSS&station=ZSPD&data=tmpc&year1=2023&month1=12&day1=31&year2=2025&month2=1&day2=1&tz=Etc%2FUTC&format=onlycomma&latlon=no&elev=no&missing=M&trace=T&direct=no&report_type=3&report_type=4"
ERA5 = "https://archive-api.open-meteo.com/v1/archive?latitude=31,31,31,31.25,31.25,31.25,31.5,31.5,31.5&longitude=121.25,121.5,121.75,121.25,121.5,121.75,121.25,121.5,121.75&start_date=2023-12-31&end_date=2024-12-31&hourly=precipitation&models=era5&cell_selection=nearest&elevation=nan,nan,nan,nan,nan,nan,nan,nan,nan&timezone=GMT&timeformat=unixtime"


def download(url):
    request = Request(url, headers={"User-Agent": "Shanghai-weather-replication/1.0"})
    with urlopen(request, timeout=180) as response:
        return response.read()


def daily_temperatures():
    metar = pd.read_csv(BytesIO(download(IEM)), na_values=["M"])
    metar["hour"] = (pd.to_datetime(metar.valid) + pd.Timedelta(hours=8)).dt.floor("h")
    extra = metar.groupby(["hour", "station"]).tmpc.max().unstack().reindex(hours)
    daily = pd.DataFrame(index=days)
    for airport, (station, code) in STATIONS.items():
        observations = []
        for year in (2023, 2024):
            blob = download(NOAA.format(year=year, station=station))
            readings = pd.read_csv(
                BytesIO(blob), usecols=["STATION", "DATE", "TMP"], dtype={"STATION": str}
            )
            assert readings.STATION.eq(station).all()
            observations.append(readings)
        rows = pd.concat(observations, ignore_index=True)
        hour = (pd.to_datetime(rows.DATE) + pd.Timedelta(hours=8)).dt.floor("h")
        fields = rows.TMP.str.split(",", expand=True)
        value = pd.to_numeric(fields[0], errors="coerce") / 10
        reported = value.groupby(hour).max().reindex(hours)
        valid = value.where((fields[0] != "+9999") & ~fields[1].isin(list("2367")))
        hourly = valid.groupby(hour).max().reindex(hours)
        sparse = hourly.resample("D").count().lt(18)
        use = hourly.index.normalize().isin(sparse[sparse].index) & reported.isna()
        hourly = hourly.fillna(extra[code].where(use))
        daily[airport + "_supplement"] = sparse.astype(int)
        daily[airport + "_n"] = hourly.resample("D").count()
        daily[airport] = hourly.resample("D").max().where(daily[airport + "_n"] >= 18)
    return daily


def hourly_precipitation():
    cells = json.loads(download(ERA5))
    assert len(cells) == 9
    grid = []
    for i, cell in enumerate(cells):
        expected = (31 + (i // 3) * 0.25, 121.25 + (i % 3) * 0.25)
        assert (cell["latitude"], cell["longitude"]) == expected
        assert cell["hourly_units"]["precipitation"] == "mm"
        # A UTC accumulation ending at 17:00 belongs to the local hour beginning at 00:00.
        hour = pd.to_datetime(cell["hourly"]["time"], unit="s") + pd.Timedelta(hours=7)
        sample = pd.Series(cell["hourly"]["precipitation"], index=hour).loc[hours]
        assert sample.notna().all()
        grid.append(sample.to_numpy() / 1000)
    return pd.DataFrame({"rain_mm": np.column_stack(grid).mean(axis=1) * 1000}, index=hours)


def compare(name, rebuilt):
    frozen = pd.read_csv(data_dir / name, index_col=0, parse_dates=[0])
    assert frozen.index.equals(rebuilt.index) and set(frozen) == set(rebuilt)
    changed = ~np.isclose(
        rebuilt[frozen.columns].to_numpy(), frozen.to_numpy(), rtol=0, atol=1e-9, equal_nan=True
    )
    print(name, int(changed.any(axis=1).sum()), "rows differ from the study inputs")
    return not changed.any()


if __name__ == "__main__":
    temperature_ok = compare("airport_days.csv", daily_temperatures())
    rain_ok = compare("precipitation.csv", hourly_precipitation())
    if not (temperature_ok and rain_ok):
        raise SystemExit(
            "The source archives differ from the study inputs. The distributed files have been left unchanged."
        )
