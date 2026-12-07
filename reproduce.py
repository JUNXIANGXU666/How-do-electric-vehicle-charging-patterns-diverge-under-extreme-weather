"""Reproduce the Shanghai station analyses and check the published estimates."""

import argparse
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from time import perf_counter

from analysis.sources import digest, ensure_workbooks

ROOT = Path(__file__).resolve().parent
STAGES = (
    "01_inputs",
    "02_sessions",
    "03_weather",
    "04_panels",
    "05_heat",
    "06_checks",
    "07_events",
    "08_bounds",
    "09_figures",
    "verify",
    "estimates",
)


def validate_inputs():
    data = ROOT / "data"
    entries = (data / "checksums.sha256").read_text(encoding="ascii").splitlines()
    expected = {"airport_days.csv", "calendar_2024.csv", "precipitation.csv", "warnings_2024.csv"}
    for entry in entries:
        sha, name = entry.split("  ")
        if name not in expected or digest(data / name) != sha:
            raise ValueError(f"Input checksum failed for {name}. Restore the distributed CSV file.")
        expected.remove(name)
    if expected:
        raise ValueError(f"Missing checksums for {sorted(expected)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--offline", action="store_true", help="Require both original workbooks in work/source/."
    )
    parser.add_argument(
        "--cplex",
        action="store_true",
        help="Verify the analytical bounds with a licensed CPLEX installation.",
    )
    args = parser.parse_args()
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        parser.error("Enable Python assertions before running the checks.")
    if args.cplex and importlib.util.find_spec("cplex") is None:
        parser.error(
            "The optional cross-check needs the CPLEX Python interface and a licence for the full models."
        )
    start = perf_counter()
    validate_inputs()
    ensure_workbooks(ROOT / "work/source", args.offline)
    for directory in ("work/derived", "results/tables", "results/figures"):
        (ROOT / directory).mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for name in (
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "OMP_NUM_THREADS",
        "BLIS_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        env[name] = "1"
    env.update(MPLBACKEND="Agg", PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    for index, stage in enumerate(STAGES, 1):
        print(f"[{index}/{len(STAGES)}] {stage}", flush=True)
        cmd = [sys.executable, "-B", str(ROOT / "analysis" / (stage + ".py"))]
        if args.cplex and stage in ("08_bounds", "verify"):
            cmd.append("--cplex")
        subprocess.run(cmd, cwd=ROOT, env=env, check=True)
    print(
        f"All checks passed in {perf_counter() - start:.0f} s. See results/tables/ and results/figures/."
    )


if __name__ == "__main__":
    main()
