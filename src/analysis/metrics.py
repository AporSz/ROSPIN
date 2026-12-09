"""Compute per-scan ABI detector and DQF metrics from cropped NetCDF files."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xarray as xr
import yaml
from scipy.ndimage import label, median_filter

from src.ingestion.crossval_loader import solar_zenith_angle


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "config.yaml"
METRIC_FIELDS = (
    "event", "time", "satellite", "band", "is_nightside",
    "n_valid_on_disk", "n_good_dqf0", "dqf_nonzero_frac",
    "dqf_1_frac", "dqf_2_frac", "dqf_3_frac", "dqf_4_frac",
    "rad_std", "bg_noise_mad", "outlier_count_5sig", "outlier_rate_ppm",
    "dqf0_fraction", "mad_sigma", "outlier_count",
    "single_pixel_count", "single_pixel_rate_ppm",
    "multi_pixel_streak_count", "multi_pixel_streak_rate_ppm",
    "max_component_size",
    "roi_lat_min", "roi_lat_max", "roi_lon_min", "roi_lon_max",
    "projection_longitude_deg", "roi_center_solar_zenith_deg",
    "roi_center_view_zenith_deg",
)


def destripe_dark_frame(
    rad_2d: np.ndarray,
    dqf_2d: np.ndarray,
    *,
    clip_sigma: float = 3.0,
) -> np.ndarray:
    """Suppress fixed-pattern column and row readout striping on DQF==0 pixels.

    Uses robust sigma-clipped column and row means so sub-ADC-step readout
    offsets are removed without being skewed by isolated bright radiation
    spikes. Preserves global median level and leaves non-DQF-0 pixels untouched.
    """
    rad = np.asarray(rad_2d, dtype=np.float64)
    dqf = np.asarray(dqf_2d)
    if rad.ndim != 2 or dqf.shape != rad.shape:
        raise ValueError("Rad and DQF must be same-shape 2-D arrays")
    if clip_sigma <= 0:
        raise ValueError("clip_sigma must be positive")

    good = np.isfinite(rad) & np.isfinite(dqf) & (dqf == 0)
    if int(good.sum()) < 25:
        return rad.astype(np.float32, copy=True)

    global_med = float(np.median(rad[good]))
    global_mad = float(1.4826 * np.median(np.abs(rad[good] - global_med)))
    if not np.isfinite(global_mad) or global_mad == 0.0:
        clipped_good = good
    else:
        clipped_good = good & (np.abs(rad - global_med) <= clip_sigma * global_mad)
        if int(clipped_good.sum()) < 25:
            clipped_good = good

    out = rad.copy()
    col_count = clipped_good.sum(axis=0)
    col_sum = np.where(clipped_good, out, 0.0).sum(axis=0)
    col_mean = np.where(col_count > 0, col_sum / np.maximum(col_count, 1), global_med)
    col_ref = float(np.median(col_mean[col_count > 0])) if np.any(col_count > 0) else global_med
    col_offset = np.where(col_count > 0, col_mean - col_ref, 0.0)
    out = np.where(good, out - col_offset[None, :], out)

    row_count = clipped_good.sum(axis=1)
    row_sum = np.where(clipped_good, out, 0.0).sum(axis=1)
    row_mean = np.where(row_count > 0, row_sum / np.maximum(row_count, 1), global_med)
    row_ref = float(np.median(row_mean[row_count > 0])) if np.any(row_count > 0) else global_med
    row_offset = np.where(row_count > 0, row_mean - row_ref, 0.0)
    out = np.where(good, out - row_offset[:, None], out)
    return out.astype(np.float32)


def compute_outlier_mask(
    rad_2d: np.ndarray,
    dqf_2d: np.ndarray,
    sigma_thresh: float = 5.0,
    filter_size: int = 3,
    *,
    destripe: bool = False,
) -> tuple[np.ndarray, float]:
    """Return positive local-median outliers on valid DQF-0 pixels and MAD scale."""
    rad = np.asarray(rad_2d)
    dqf = np.asarray(dqf_2d)
    if rad.ndim != 2 or dqf.shape != rad.shape:
        raise ValueError("Rad and DQF must be same-shape 2-D arrays")
    if filter_size < 1 or filter_size % 2 == 0:
        raise ValueError("filter_size must be a positive odd integer")
    if sigma_thresh <= 0:
        raise ValueError("sigma_thresh must be positive")

    good = np.isfinite(rad) & np.isfinite(dqf) & (dqf == 0)
    if int(good.sum()) < 25:
        return np.zeros(rad.shape, dtype=bool), float("nan")

    if destripe:
        rad = destripe_dark_frame(rad, dqf)

    fill_value = float(np.median(rad[good]))
    filtered_input = np.where(good, rad, fill_value)
    local_median = median_filter(filtered_input, size=filter_size, mode="nearest")
    residual = (rad - local_median)[good]
    residual_median = float(np.median(residual))
    mad_sigma = float(1.4826 * np.median(np.abs(residual - residual_median)))
    if not np.isfinite(mad_sigma) or mad_sigma == 0:
        return np.zeros(rad.shape, dtype=bool), mad_sigma

    residual_2d = rad - local_median
    outliers = good & ((residual_2d - residual_median) > sigma_thresh * mad_sigma)
    return outliers, mad_sigma


def compute_scan_metrics(
    rad_2d: np.ndarray,
    dqf_2d: np.ndarray,
    sigma_thresh: float = 5.0,
    filter_size: int = 3,
    *,
    destripe: bool = False,
) -> dict[str, int | float]:
    """Compute DQF and positive local-spike metrics for one native-grid scan."""
    rad = np.asarray(rad_2d)
    dqf = np.asarray(dqf_2d)
    if rad.ndim != 2 or dqf.shape != rad.shape:
        raise ValueError("Rad and DQF must be same-shape 2-D arrays")
    if filter_size < 1 or filter_size % 2 == 0:
        raise ValueError("filter_size must be a positive odd integer")
    if sigma_thresh <= 0:
        raise ValueError("sigma_thresh must be positive")

    on_disk = np.isfinite(rad) & np.isfinite(dqf) & (dqf >= 0)
    n_valid = int(on_disk.sum())
    if n_valid == 0:
        return {
            "n_valid_on_disk": 0, "n_good_dqf0": 0,
            "dqf_nonzero_frac": np.nan,
            **{f"dqf_{code}_frac": np.nan for code in (1, 2, 3, 4)},
            "rad_std": np.nan, "bg_noise_mad": np.nan,
            "outlier_count_5sig": 0, "outlier_rate_ppm": np.nan,
            "dqf0_fraction": np.nan, "mad_sigma": np.nan, "outlier_count": 0,
            "single_pixel_count": 0, "single_pixel_rate_ppm": np.nan,
            "multi_pixel_streak_count": 0,
            "multi_pixel_streak_rate_ppm": np.nan, "max_component_size": 0,
        }

    dqf_valid = dqf[on_disk]
    dqf_nonzero_frac = float(np.mean(dqf_valid != 0))
    dqf_fractions = {
        f"dqf_{code}_frac": float(np.mean(dqf_valid == code))
        for code in (1, 2, 3, 4)
    }
    good = on_disk & (dqf == 0)
    n_good = int(good.sum())
    if n_good < 25:
        return {
            "n_valid_on_disk": n_valid, "n_good_dqf0": n_good,
            "dqf_nonzero_frac": dqf_nonzero_frac, **dqf_fractions,
            "rad_std": float(np.std(rad[good])) if n_good else np.nan,
            "bg_noise_mad": np.nan, "outlier_count_5sig": 0,
            "outlier_rate_ppm": np.nan,
            "dqf0_fraction": float(n_good / n_valid),
            "mad_sigma": np.nan, "outlier_count": 0,
            "single_pixel_count": 0, "single_pixel_rate_ppm": np.nan,
            "multi_pixel_streak_count": 0,
            "multi_pixel_streak_rate_ppm": np.nan, "max_component_size": 0,
        }

    outlier_mask, mad_sigma = compute_outlier_mask(
        rad, dqf, sigma_thresh=sigma_thresh, filter_size=filter_size, destripe=destripe
    )
    component_labels, component_count = label(
        outlier_mask, structure=np.ones((3, 3), dtype=np.uint8)
    )
    component_sizes = np.bincount(component_labels.ravel())[1:]
    single_pixel_count = int(np.count_nonzero(component_sizes == 1))
    multi_pixel_streak_count = int(np.count_nonzero(component_sizes >= 2))
    max_component_size = int(component_sizes.max()) if component_count else 0
    count = int(outlier_mask.sum())
    return {
        "n_valid_on_disk": n_valid, "n_good_dqf0": n_good,
        "dqf_nonzero_frac": dqf_nonzero_frac, **dqf_fractions,
        "rad_std": float(np.std(rad[good])),
        "bg_noise_mad": mad_sigma, "outlier_count_5sig": count,
        "outlier_rate_ppm": float(count / n_good * 1e6),
        "dqf0_fraction": float(n_good / n_valid),
        "mad_sigma": mad_sigma, "outlier_count": count,
        "single_pixel_count": single_pixel_count,
        "single_pixel_rate_ppm": float(single_pixel_count / n_good * 1e6),
        "multi_pixel_streak_count": multi_pixel_streak_count,
        "multi_pixel_streak_rate_ppm": float(multi_pixel_streak_count / n_good * 1e6),
        "max_component_size": max_component_size,
    }


def _scalar_timestamp(dataset: xr.Dataset) -> datetime | pd.Timestamp:
    for key in ("t", "time"):
        if key in dataset.coords or key in dataset:
            values = np.asarray(dataset[key].values)
            if values.size == 1:
                ts = pd.Timestamp(values.reshape(-1)[0])
                if ts.tzinfo is None:
                    ts = ts.tz_localize("UTC")
                return ts.tz_convert("UTC")
            if key == "time":
                raise ValueError("A per-scan dataset must contain one time value")
    value = dataset.attrs.get("time_coverage_start")
    if value:
        return pd.Timestamp(value).tz_convert("UTC").to_pydatetime()
    raise ValueError("Scan has no scalar t/time coordinate or time_coverage_start")


def _view_zenith(latitude: float, longitude: float, projection: dict[str, Any]) -> float:
    """Approximate geocentric view zenith angle at the ROI center."""
    a = float(projection["semi_major_axis"])
    b = float(projection["semi_minor_axis"])
    h = float(projection["perspective_point_height"])
    lon0 = np.deg2rad(float(projection["longitude_of_projection_origin"]))
    lat = np.deg2rad(latitude)
    lon = np.deg2rad(longitude)
    e2 = 1 - (b * b) / (a * a)
    geocentric_lat = np.arctan((1 - e2) * np.tan(lat))
    radius = b / np.sqrt(1 - e2 * np.cos(geocentric_lat) ** 2)
    px = radius * np.cos(geocentric_lat) * np.cos(lon - lon0)
    py = radius * np.cos(geocentric_lat) * np.sin(lon - lon0)
    pz = radius * np.sin(geocentric_lat)
    satellite = np.array([a + h, 0.0, 0.0])
    target = np.array([px, py, pz])
    normal = np.array([px / (a * a), py / (a * a), pz / (b * b)])
    view = satellite - target
    cosine = np.dot(normal, view) / (np.linalg.norm(normal) * np.linalg.norm(view))
    return float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0))))


def process_abi_dataset(
    ds: xr.Dataset,
    satellite: str,
    band: str,
    *,
    event: str = "",
    roi_lat_lon: dict[str, float] | None = None,
    destripe_c02: bool = False,
) -> pd.DataFrame:
    """Process either one 2-D scalar-t scan or a 3-D time/y/x dataset."""
    if "Rad" not in ds or "DQF" not in ds:
        raise ValueError("Dataset must contain Rad and DQF")
    rad_data, dqf_data = ds["Rad"], ds["DQF"]
    if rad_data.dims != dqf_data.dims or rad_data.ndim not in (2, 3):
        raise ValueError("Rad and DQF must have matching 2-D or 3-D dimensions")
    if rad_data.ndim == 2:
        scans = [( _scalar_timestamp(ds), rad_data.values, dqf_data.values)]
    else:
        time_dim = next((dim for dim in rad_data.dims if dim.lower() == "time"), None)
        if time_dim is None or time_dim not in ds.coords:
            raise ValueError("3-D Rad/DQF data require a time coordinate")
        scans = []
        for index in range(ds.sizes[time_dim]):
            timestamp = pd.Timestamp(ds["time"].isel({time_dim: index}).values)
            timestamp = (
                timestamp.tz_localize("UTC")
                if timestamp.tzinfo is None
                else timestamp.tz_convert("UTC")
            )
            scans.append((
                timestamp,
                rad_data.isel({time_dim: index}).values,
                dqf_data.isel({time_dim: index}).values,
            ))

    attrs = ds.attrs
    projection = ds.get("goes_imager_projection")
    projection_attrs = projection.attrs if projection is not None else {}
    roi = roi_lat_lon or {
        key: float(attrs[name])
        for key, name in (
            ("lat_min", "roi_lat_min"), ("lat_max", "roi_lat_max"),
            ("lon_min", "roi_lon_min"), ("lon_max", "roi_lon_max"),
        )
        if name in attrs
    }
    center_lat = (float(roi["lat_min"]) + float(roi["lat_max"])) / 2 if roi else np.nan
    center_lon = (float(roi["lon_min"]) + float(roi["lon_max"])) / 2 if roi else np.nan
    projection_longitude = float(projection_attrs.get("longitude_of_projection_origin", np.nan))

    rows = []
    for timestamp, rad, dqf in scans:
        sza = solar_zenith_angle(timestamp, center_lat, center_lon) if roi else np.nan
        apply_destripe = bool(
            destripe_c02 and band.upper() == "C02" and (not roi or (np.isfinite(sza) and sza > 90.0))
        )
        metrics = compute_scan_metrics(rad, dqf, destripe=apply_destripe)
        view_zenith = (
            _view_zenith(center_lat, center_lon, projection_attrs)
            if roi and {"semi_major_axis", "semi_minor_axis", "perspective_point_height", "longitude_of_projection_origin"} <= projection_attrs.keys()
            else np.nan
        )
        rows.append({
            "event": event, "time": timestamp, "satellite": satellite.upper(),
            "band": band.upper(),
            "is_nightside": bool(sza > 90) if band.upper() == "C02" and roi else (pd.NA if band.upper() == "C02" else False),
            **metrics,
            "roi_lat_min": roi.get("lat_min", np.nan) if roi else np.nan,
            "roi_lat_max": roi.get("lat_max", np.nan) if roi else np.nan,
            "roi_lon_min": roi.get("lon_min", np.nan) if roi else np.nan,
            "roi_lon_max": roi.get("lon_max", np.nan) if roi else np.nan,
            "projection_longitude_deg": projection_longitude,
            "roi_center_solar_zenith_deg": sza,
            "roi_center_view_zenith_deg": view_zenith,
        })
    return pd.DataFrame(rows, columns=METRIC_FIELDS)


def process_event_scans(
    processed_root: str | Path = PROJECT_ROOT / "data" / "processed",
    *,
    events: list[str] | None = None,
    destripe_c02: bool = False,
) -> pd.DataFrame:
    """Read each cropped scan under the selected event directories."""
    root = Path(processed_root)
    event_names = events or sorted(path.name for path in root.iterdir() if path.is_dir())
    rows: list[pd.DataFrame] = []
    for event in event_names:
        event_root = root / event
        if not event_root.is_dir():
            continue
        for satellite_dir in sorted(p for p in event_root.iterdir() if p.is_dir()):
            for band_dir in sorted(p for p in satellite_dir.iterdir() if p.is_dir()):
                for path in sorted(band_dir.glob("*.nc")):
                    with xr.open_dataset(path, engine="h5netcdf") as ds:
                        rows.append(process_abi_dataset(
                            ds, satellite_dir.name, band_dir.name,
                            event=event,
                            destripe_c02=destripe_c02,
                        ))
    if not rows:
        raise FileNotFoundError(f"No cropped scan NetCDF files found under {root}")
    result = pd.concat(rows, ignore_index=True)
    return result.sort_values(["event", "satellite", "band", "time"]).reset_index(drop=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export per-scan GOES ABI metrics.")
    parser.add_argument("--processed-root", type=Path, default=PROJECT_ROOT / "data" / "processed")
    parser.add_argument("--exports-dir", type=Path, default=PROJECT_ROOT / "data" / "exports")
    parser.add_argument("--events", nargs="*")
    parser.add_argument(
        "--destripe-c02",
        action="store_true",
        help="Apply sigma-clipped column/row de-striping to nightside C02 scans before MAD filtering",
    )
    args = parser.parse_args(argv)
    try:
        frame = process_event_scans(
            args.processed_root, events=args.events, destripe_c02=args.destripe_c02
        )
        args.exports_dir.mkdir(parents=True, exist_ok=True)
        parquet_path = args.exports_dir / "all_events_metrics.parquet"
        csv_path = args.exports_dir / "all_events_metrics.csv"
        frame.to_parquet(parquet_path, index=False)
        frame.to_csv(csv_path, index=False, na_rep="")
        print(f"Exported {len(frame)} scan metrics to {parquet_path} and {csv_path}")
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
