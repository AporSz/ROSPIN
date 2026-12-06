from __future__ import annotations

import argparse
import os
import re
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests
import xarray as xr
import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"
DEFAULT_DATES = ["20240510", "20240511", "20240512", "20240514", "20240515"]
DATES = DEFAULT_DATES
OUT_DIR = "data/swpc"

BASE_XRS = "https://data.ngdc.noaa.gov/platforms/solar-space-observing-satellites/goes/goes16/l2/data/xrsf-l2-avg1m_science"
BASE_SGPS = "https://data.ngdc.noaa.gov/platforms/solar-space-observing-satellites/goes/goes16/l2/data/sgps-l2-avg1m"


def _parse_utc(value: str, label: str) -> datetime:
    normalized = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"{label} is not a valid ISO-8601 timestamp: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{label} must include a timezone offset (e.g., Z)")
    return parsed.astimezone(timezone.utc)


def dates_from_config(config_or_path: dict[str, Any] | str | Path = CONFIG_PATH) -> list[str]:
    """Expand configured non-null UTC event/baseline windows into sorted YYYYMMDD strings."""
    if isinstance(config_or_path, (str, Path)):
        with Path(config_or_path).open(encoding="utf-8") as stream:
            config = yaml.safe_load(stream)
    else:
        config = config_or_path

    if not isinstance(config, dict):
        raise ValueError("Configuration must contain a YAML mapping")

    events = config.get("events", {})
    if not isinstance(events, dict):
        raise ValueError("config.events must be a mapping")

    collected: set[str] = set()
    for name, window in events.items():
        if not isinstance(window, dict):
            continue
        raw_start = window.get("start")
        raw_end = window.get("end")
        if raw_start is None or raw_end is None:
            continue
        if not isinstance(raw_start, str) or not isinstance(raw_end, str):
            raise ValueError(f"events.{name} start/end must be ISO-8601 strings or null")

        start_dt = _parse_utc(raw_start, f"events.{name}.start")
        end_dt = _parse_utc(raw_end, f"events.{name}.end")
        if end_dt < start_dt:
            raise ValueError(f"events.{name}.end must not precede start")

        day = start_dt.date()
        last_day = end_dt.date()
        while day <= last_day:
            collected.add(day.strftime("%Y%m%d"))
            day += timedelta(days=1)

    return sorted(collected)


def fetch_daily_nc(base_url: str, prefix: str, ymd: str, out_dir: str | Path = OUT_DIR) -> str:
    os.makedirs(out_dir, exist_ok=True)
    yyyy, mm = ymd[:4], ymd[4:6]
    folder_url = f"{base_url}/{yyyy}/{mm}/"
    resp = requests.get(folder_url, timeout=30)
    resp.raise_for_status()
    html = resp.text
    match = re.search(rf"({prefix}_g16_d{ymd}_v[\d-]+\.nc)", html)
    if not match:
        raise FileNotFoundError(f"No file found for {prefix} on {ymd}")
    fname = match.group(1)
    local_path = os.path.join(str(out_dir), fname)
    if not os.path.exists(local_path):
        r = requests.get(folder_url + fname, timeout=60)
        r.raise_for_status()
        with open(local_path, "wb") as f:
            f.write(r.content)
    return local_path


def clean_flux(arr: np.ndarray) -> np.ndarray:
    """Replace negative NOAA sentinel fill values with NaN."""
    out = np.asarray(arr, dtype=np.float64).copy()
    out[out < 0] = np.nan
    return out


def extract_integral_protons(ds_p: xr.Dataset, verbose: bool = False) -> pd.DataFrame:
    """Estimate >10, >50, and >100 MeV flux using SGPS spectra and the >500 tail."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        diff_da = ds_p["AvgDiffProtonFlux"]
        channel_dims = [dim for dim in diff_da.dims if "chan" in dim.lower()]
        if len(channel_dims) != 1 or "time" not in diff_da.dims:
            raise ValueError("AvgDiffProtonFlux requires time and one channel dimension")
        channel_dim = channel_dims[0]
        sensor_dims = [dim for dim in diff_da.dims if dim not in {"time", channel_dim}]
        diff_values = clean_flux(
            diff_da.transpose("time", *sensor_dims, channel_dim).values
        )
        n_time, n_channel = diff_values.shape[0], diff_values.shape[-1]
        n_sensor = int(np.prod(diff_values.shape[1:-1])) if sensor_dims else 1
        diff_values = diff_values.reshape(n_time, n_sensor, n_channel)

        int_da = ds_p["AvgIntProtonFlux"]
        if "time" not in int_da.dims or set(int_da.dims) != {"time", *sensor_dims}:
            raise ValueError("AvgIntProtonFlux dimensions do not match differential sensor dimensions")
        int_values = clean_flux(
            int_da.transpose("time", *sensor_dims).values
        ).reshape(n_time, n_sensor)

        lower_da = ds_p["DiffProtonLowerEnergy"]
        upper_da = ds_p["DiffProtonUpperEnergy"]
        if not set(lower_da.dims) <= {*sensor_dims, channel_dim} or not set(upper_da.dims) <= {*sensor_dims, channel_dim}:
            raise ValueError("Differential energy bounds have unexpected dimensions")
        lower_values = np.asarray(
            lower_da.transpose(*sensor_dims, channel_dim).values
            if sensor_dims else lower_da.transpose(channel_dim).values,
            dtype=np.float64,
        ).reshape(n_sensor, n_channel)
        upper_values = np.asarray(
            upper_da.transpose(*sensor_dims, channel_dim).values
            if sensor_dims else upper_da.transpose(channel_dim).values,
            dtype=np.float64,
        ).reshape(n_sensor, n_channel)

    flux_units = str(diff_da.attrs.get("units", "")).lower()
    bound_units = str(lower_da.attrs.get("units", "")).lower()
    if "kev" in bound_units:
        lower_mev, upper_mev = lower_values / 1000.0, upper_values / 1000.0
    elif "mev" in bound_units:
        lower_mev, upper_mev = lower_values, upper_values
    else:
        raise ValueError(f"Unsupported differential energy units: {bound_units!r}")
    if "kev" in flux_units:
        energy_scale = 1000.0
    elif "mev" in flux_units:
        energy_scale = 1.0
    else:
        raise ValueError(f"Unsupported differential flux units: {flux_units!r}")
    if not np.all(np.isfinite(lower_mev)) or not np.all(np.isfinite(upper_mev)):
        raise ValueError("Differential energy bounds contain non-finite values")
    if np.any(upper_mev <= lower_mev):
        raise ValueError("Differential energy upper bounds must exceed lower bounds")
    centers = np.sqrt(lower_mev * upper_mev)
    order = np.argsort(centers, axis=1)
    centers = np.take_along_axis(centers, order, axis=1) * energy_scale
    diff_values = np.take_along_axis(diff_values, order[None, :, :], axis=2)
    if np.any(np.diff(centers, axis=1) <= 0):
        raise ValueError("SGPS differential energy channel centers must be unique")

    if verbose:
        print("SGPS differential lower edges by sensor (MeV):", np.round(lower_mev, 2))
        print("SGPS flux units:", flux_units, "| bound units:", bound_units)

    # SGPS energy channels are broad and overlap. Treat each channel flux as a
    # spectral sample at its geometric-mean energy, interpolate linearly in
    # energy between samples, and hold the final sample through 500 MeV. The
    # product's integral channel is >500 MeV, not >100 MeV.
    def integral_above(threshold_mev: float) -> np.ndarray:
        lower = threshold_mev * energy_scale
        upper = 500.0 * energy_scale
        per_sensor = np.full((n_time, n_sensor), np.nan)
        for sensor in range(n_sensor):
            energies = centers[sensor]
            lo_index = max(int(np.searchsorted(energies, lower, side="right")) - 1, 0)
            hi_index = min(int(np.searchsorted(energies, upper, side="left")), n_channel - 1)
            channel_slice = slice(lo_index, hi_index + 1)
            sample_energy = energies[channel_slice]
            sample_flux = diff_values[:, sensor, channel_slice]
            eligible = (
                np.all(np.isfinite(sample_flux), axis=1)
                & np.isfinite(int_values[:, sensor])
                & (energies[0] <= lower)
                & (energies[-1] < upper)
            )
            interior = sample_energy[(sample_energy > lower) & (sample_energy < upper)]
            integration_grid = np.concatenate(([lower], interior, [upper]))
            if integration_grid.size < 2:
                continue
            for time_index in np.flatnonzero(eligible):
                interpolated = np.interp(
                    integration_grid,
                    sample_energy,
                    sample_flux[time_index],
                )
                per_sensor[time_index, sensor] = (
                    np.trapezoid(interpolated, integration_grid)
                    + int_values[time_index, sensor]
                )
        counts = np.isfinite(per_sensor).sum(axis=1)
        result = np.full(n_time, np.nan)
        valid = counts > 0
        result[valid] = np.nansum(per_sensor, axis=1)[valid] / counts[valid]
        return result

    gt10 = integral_above(10.0)
    gt50 = integral_above(50.0)
    gt100 = integral_above(100.0)

    return pd.DataFrame({
        "time": pd.to_datetime(ds_p["time"].values, utc=True),
        "proton_gt10": gt10,
        "proton_gt50": gt50,
        "proton_gt100": gt100,
    })


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Fetch GOES-16 XRS X-ray and SGPS integral proton fluxes for configured dates."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PATH,
        help="Path to YAML configuration file (default: config/config.yaml)",
    )
    parser.add_argument(
        "--dates",
        nargs="+",
        help="Explicit YYYYMMDD date strings (overrides config/config.yaml)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        help="Output directory for NetCDF cache and Parquet export (overrides paths.swpc)",
    )
    args = parser.parse_args(argv)

    config: dict[str, Any] = {}
    if args.config.exists():
        with args.config.open(encoding="utf-8") as stream:
            loaded = yaml.safe_load(stream)
            if isinstance(loaded, dict):
                config = loaded

    if args.dates:
        target_dates = sorted({d.strip() for d in args.dates if d.strip()})
    else:
        configured_dates = dates_from_config(config) if config else []
        target_dates = configured_dates or list(DEFAULT_DATES)

    out_dir = args.out_dir or (PROJECT_ROOT / config.get("paths", {}).get("swpc", OUT_DIR))
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Fetching SWPC XRS & SGPS archives for {len(target_dates)} UTC day(s): {', '.join(target_dates)}")

    records = []
    for idx, ymd in enumerate(target_dates):
        xrs_file = fetch_daily_nc(BASE_XRS, "sci_xrsf-l2-avg1m", ymd, out_dir=out_dir)
        sgps_file = fetch_daily_nc(BASE_SGPS, "sci_sgps-l2-avg1m", ymd, out_dir=out_dir)

        with xr.open_dataset(xrs_file, engine="netcdf4") as ds_x, \
             xr.open_dataset(sgps_file, engine="netcdf4") as ds_p:

            xrsb_flag = ds_x["xrsb_flag"].values
            xrsa = clean_flux(ds_x["xrsa_flux"].values)
            xrsb = clean_flux(ds_x["xrsb_flux"].values)
            xrsb[xrsb_flag != 0] = np.nan

            df_x = pd.DataFrame({
                "time": pd.to_datetime(ds_x["time"].values, utc=True),
                "xrsa_flux": xrsa,
                "xrsb_flux": xrsb,
                "xrsb_flag": xrsb_flag,
            })

            df_p = extract_integral_protons(ds_p, verbose=(idx == 0))

            merged = pd.merge_asof(
                df_x.sort_values("time"),
                df_p.sort_values("time"),
                on="time",
                tolerance=pd.Timedelta("1min"),
                direction="nearest",
            )
            records.append(merged)

    full_df = pd.concat(records, ignore_index=True)
    out_path = out_dir / "goes16_swpc_flux.parquet"
    full_df.to_parquet(out_path, index=False)

    print(f"\nSaved {len(full_df)} rows to {out_path}")
    print(full_df[["xrsb_flux", "proton_gt10", "proton_gt50", "proton_gt100"]].describe())
    print("Time range:", full_df["time"].min(), "->", full_df["time"].max())


if __name__ == "__main__":
    main()
