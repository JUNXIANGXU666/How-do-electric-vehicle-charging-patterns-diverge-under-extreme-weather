"""Check the result inventory and the numerical contrasts highlighted in the study."""

from math import expm1, isclose

import pandas as pd
from common import fig, tab

ROWS = {
    "1": 10,
    "2": 64,
    "3": 5,
    "A1": 35,
    "A2": 10,
    "B1": 9,
    "C1": 1024,
    "C2": 608,
    "C3": 127,
    "C4": 28,
    "event_bounds": 56,
    "event_deviations": 906,
    "gaps": 117,
    "heat_bounds": 38,
    "matched_energy": 4545,
    "phase_bounds": 21,
    "PPML_checks": 57,
    "rain": 78,
    "recovery": 262,
    "reference_bounds": 19,
    "tariff_calendar": 112,
    "type_means": 40,
    "Wald": 20,
}
tables = {name: pd.read_csv(tab / f"{name}.csv") for name in ROWS}
for name, n in ROWS.items():
    assert len(tables[name]) == n, (name, len(tables[name]), n)
for name in [*range(1, 10), "C1", "C2"]:
    path = fig / f"Figure_{name}.pdf"
    with path.open("rb") as stream:
        assert stream.read(5) == b"%PDF-", path.name
    assert path.stat().st_size > 1000, path.name


def check(label, value, expected, units):
    if not isclose(value, expected, rel_tol=1e-6, abs_tol=1e-5):
        raise ValueError(f"{label}: expected {expected}, obtained {value}")
    print(f"  {label}: {value:.3f} {units}")


heat = tables["2"].set_index(["site", "outcome", "term"])
storm = tables["event_deviations"].set_index(["group", "event", "phase", "outcome"])
eves = tables["C3"].set_index(["group", "phase", "outcome"])
bounds = tables["phase_bounds"].set_index(["site", "period", "phase"])
check(
    "A4 energy per session at or above 37 °C",
    100 * expm1(heat.at[("A4", "mean", "T8"), "b"]),
    100 * expm1(0.1570900921),
    "%",
)
for group, expected in (("Bus", 28.44263553), ("Truck", -39.3284025)):
    check(
        f"{group} energy during the impact of Kong-rey",
        100 * storm.at[(group, "Kong-rey", "Impact", "energy"), "d"],
        expected,
        "%",
    )
check(
    "Taxi energy during preparation for Bebinca",
    100 * eves.at[("Taxi", "Preparation", "energy"), "pooled"],
    20.82009826,
    "%",
)
check(
    "Taxi energy after excluding four comparison windows",
    100 * eves.at[("Taxi", "Bebinca eve", "energy"), "pooled"],
    24.41800845,
    "%",
)
check(
    "A4 preparation, lower endpoint",
    100 * bounds.at[("A4", "peak", "Preparation"), "L"],
    -0.5456009899,
    "percentage points",
)
check(
    "A4 preparation, upper endpoint",
    100 * bounds.at[("A4", "peak", "Preparation"), "U"],
    -0.1353403111,
    "percentage points",
)
assert tables["3"].set_index("group").at["Bus", "Kong-rey"] == 27
assert pd.isna(tables["3"].set_index("group").at["Truck", "Kong-rey"])
print(f"Checked {len(ROWS)} result tables and 11 figures.")
