"""Render a publication-grade nightside C02 detector 'snow' visual stamp figure."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd
import xarray as xr
from scipy.ndimage import median_filter

from src.analysis.metrics import _scalar_timestamp
from src.ingestion.crossval_loader import solar_zenith_angle


PROJECT_ROOT = Path(__file__).resolve().parents[2]
STYLE_PATH = PROJECT_ROOT / "src" / "visualization" / "plot_style.mplstyle"
DEFAULT_BASELINE_DIR = PROJECT_ROOT / "data" / "processed" / "baseline" / "G16" / "C02"
DEFAULT_STORM_DIR = PROJECT_ROOT / "data" / "processed" / "event_1" / "G16" / "C02"
DEFAULT_SWPC_PATH = PROJECT_ROOT / "data" / "swpc" / "goes16_swpc_flux.parquet"
DEFAULT_OUTPUT = PROJECT_ROOT / "figures" / "figure_5_detector_snow_stamp.png"


@dataclass(frozen=True)
class DetectedScan:
    """Cropped nightside C02 scan and its >5 sigma_MAD spike mask."""

    path: Path
    timestamp: pd.Timestamp
    rad: np.ndarray
    dqf: np.ndarray
    good_mask: np.ndarray
    residual: np.ndarray
    residual_median: float
    mad_sigma: float
    spike_mask: np.ndarray
    outlier_count_5sig: int
    outlier_rate_ppm: float
    solar_zenith_deg: float
    roi_bounds: tuple[float, float, float, float] | None


def detect_positive_spikes(
    rad_2d: np.ndarray,
    dqf_2d: np.ndarray,
    *,
    sigma_thresh: float = 5.0,
    filter_size: int = 3,
) -> dict[str, Any]:
    """Apply the exact metrics.py DQF masking and 3x3 local-median >5 sigma_MAD filter."""
    rad = np.asarray(rad_2d, dtype=np.float64)
    dqf = np.asarray(dqf_2d, dtype=np.float64)
    if rad.ndim != 2 or dqf.shape != rad.shape:
        raise ValueError("Rad and DQF must be same-shape 2-D arrays")
    if filter_size < 1 or filter_size % 2 == 0:
        raise ValueError("filter_size must be a positive odd integer")
    if sigma_thresh <= 0:
        raise ValueError("sigma_thresh must be positive")

    on_disk = np.isfinite(rad) & np.isfinite(dqf) & (dqf >= 0)
    good = on_disk & (dqf == 0)
    n_good = int(good.sum())
    if n_good < 25:
        return {
            "good_mask": good,
            "residual": np.full_like(rad, np.nan),
            "residual_median": np.nan,
            "mad_sigma": np.nan,
            "spike_mask": np.zeros(rad.shape, dtype=bool),
            "outlier_count_5sig": 0,
            "outlier_rate_ppm": np.nan,
        }

    fill_value = float(np.median(rad[good]))
    filtered_input = np.where(good, rad, fill_value)
    local_median = median_filter(filtered_input, size=filter_size, mode="nearest")
    residual_2d = rad - local_median
    res_good = residual_2d[good]
    residual_median = float(np.median(res_good))
    mad_sigma = float(1.4826 * np.median(np.abs(res_good - residual_median)))

    if not np.isfinite(mad_sigma) or mad_sigma == 0.0:
        spike_mask = np.zeros(rad.shape, dtype=bool)
    else:
        spike_mask = good & ((residual_2d - residual_median) > (sigma_thresh * mad_sigma))

    count = int(np.count_nonzero(spike_mask))
    rate_ppm = float(count / n_good * 1e6)
    return {
        "good_mask": good,
        "residual": residual_2d,
        "residual_median": residual_median,
        "mad_sigma": mad_sigma,
        "spike_mask": spike_mask,
        "outlier_count_5sig": count,
        "outlier_rate_ppm": rate_ppm,
    }


def _extract_roi_bounds(attrs: dict[str, Any]) -> tuple[float, float, float, float] | None:
    keys = ("roi_lat_min", "roi_lat_max", "roi_lon_min", "roi_lon_max")
    if all(key in attrs for key in keys):
        return tuple(float(attrs[key]) for key in keys)  # type: ignore[return-value]
    return None


def _load_candidate_scan(
    path: Path,
    *,
    sigma_thresh: float = 5.0,
    filter_size: int = 3,
) -> DetectedScan:
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        if "Rad" not in ds or "DQF" not in ds:
            raise ValueError(f"{path.name} is missing required Rad/DQF variables")
        ts = pd.Timestamp(_scalar_timestamp(ds))
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        else:
            ts = ts.tz_convert("UTC")
        rad = np.asarray(ds["Rad"].values, dtype=np.float32)
        dqf = np.asarray(ds["DQF"].values, dtype=np.float32)
        roi = _extract_roi_bounds(ds.attrs)

    if roi is not None:
        center_lat = 0.5 * (roi[0] + roi[1])
        center_lon = 0.5 * (roi[2] + roi[3])
        sza = float(solar_zenith_angle(ts, center_lat, center_lon))
    else:
        sza = float("nan")

    det = detect_positive_spikes(rad, dqf, sigma_thresh=sigma_thresh, filter_size=filter_size)
    return DetectedScan(
        path=path,
        timestamp=ts,
        rad=rad,
        dqf=dqf,
        good_mask=det["good_mask"],
        residual=det["residual"],
        residual_median=det["residual_median"],
        mad_sigma=det["mad_sigma"],
        spike_mask=det["spike_mask"],
        outlier_count_5sig=det["outlier_count_5sig"],
        outlier_rate_ppm=det["outlier_rate_ppm"],
        solar_zenith_deg=sza,
        roi_bounds=roi,
    )


def _utc_hour_distance(ts: pd.Timestamp, target_hour: float) -> float:
    hour = ts.hour + ts.minute / 60.0 + ts.second / 3600.0
    delta = abs(hour - target_hour)
    return min(delta, 24.0 - delta)


def select_nightside_scan(
    scan_dir: str | Path,
    *,
    prefer_spikes: bool,
    target_utc_hour: float = 7.0,
    min_sza_deg: float = 90.0,
    deep_night_sza_deg: float = 105.0,
) -> DetectedScan:
    """Select a nightside (SZA > 90 deg) C02 scan near local midnight."""
    directory = Path(scan_dir)
    if not directory.is_dir():
        raise FileNotFoundError(f"Scan directory does not exist: {directory}")
    nc_files = sorted(directory.glob("*.nc"))
    if not nc_files:
        raise FileNotFoundError(f"No cropped NetCDF files found in {directory}")

    # First pass: inspect timestamps and SZA cheaply before loading full arrays
    # when a directory contains a full 24-hour stack (144 scans).
    eligible_paths: list[tuple[Path, float, float]] = []
    for path in nc_files:
        with xr.open_dataset(path, engine="h5netcdf") as ds:
            ts = pd.Timestamp(_scalar_timestamp(ds))
            ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
            roi = _extract_roi_bounds(ds.attrs)
        if roi is not None:
            sza = float(solar_zenith_angle(ts, 0.5 * (roi[0] + roi[1]), 0.5 * (roi[2] + roi[3])))
        else:
            sza = float("nan")
        if np.isnan(sza) or sza > min_sza_deg:
            eligible_paths.append((path, sza, _utc_hour_distance(ts, target_utc_hour)))

    if not eligible_paths:
        raise ValueError(
            f"No nightside scans (SZA > {min_sza_deg} deg) found in {directory}"
        )

    deep_night = [
        item for item in eligible_paths
        if np.isnan(item[1]) or item[1] >= deep_night_sza_deg
    ]
    pool = deep_night or eligible_paths

    if not prefer_spikes:
        # Quiet reference: pick the deep-night scan closest to local solar midnight.
        pool.sort(key=lambda item: (item[2], item[0].name))
        return _load_candidate_scan(pool[0][0])

    # Storm scan: prioritize scans closest to target midnight hour first, and among
    # scans within +-2 h of midnight (or full deep-night pool if sparse) select the
    # clearest storm hit count while staying well inside astronomical darkness.
    near_midnight = [item for item in pool if item[2] <= 2.5]
    candidates = near_midnight or pool
    loaded = [_load_candidate_scan(item[0]) for item in candidates]
    loaded.sort(
        key=lambda scan: (
            scan.outlier_count_5sig > 0,
            scan.outlier_count_5sig,
            -_utc_hour_distance(scan.timestamp, target_utc_hour),
        ),
        reverse=True,
    )
    return loaded[0]


def lookup_swpc_flux(
    swpc_path: str | Path | None,
    timestamp: pd.Timestamp,
    *,
    tolerance: pd.Timedelta = pd.Timedelta("15min"),
) -> dict[str, float]:
    """Look up nearest concurrent >10, >50, >100 MeV proton and XRS-B flux values."""
    empty = {
        "proton_gt10": float("nan"),
        "proton_gt50": float("nan"),
        "proton_gt100": float("nan"),
        "xrsb_flux": float("nan"),
    }
    if swpc_path is None:
        return empty
    path = Path(swpc_path)
    if not path.is_file():
        return empty

    df = pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path)
    if df.empty or "time" not in df.columns:
        return empty

    df = df.copy()
    df["time"] = pd.to_datetime(df["time"], utc=True).astype("datetime64[ns, UTC]")
    df = df.sort_values("time").reset_index(drop=True)
    ts_utc = pd.Timestamp(timestamp)
    ts_utc = ts_utc.tz_localize("UTC") if ts_utc.tzinfo is None else ts_utc.tz_convert("UTC")
    target = pd.DataFrame({"time": pd.Series([ts_utc], dtype="datetime64[ns, UTC]")})
    joined = pd.merge_asof(target, df, on="time", direction="nearest", tolerance=tolerance)
    row = joined.iloc[0]
    return {
        col: float(row[col]) if col in joined.columns and pd.notna(row[col]) else float("nan")
        for col in empty
    }


def _zoom_window(
    scan: DetectedScan,
    zoom_size: int = 100,
) -> tuple[int, int, int, int, tuple[int, int] | None]:
    """Return (y0, y1, x0, x1, peak_yx) for a zoomed inset centered on the peak spike."""
    ny, nx = scan.rad.shape
    size_y = min(zoom_size, ny)
    size_x = min(zoom_size, nx)
    spike_ys, spike_xs = np.nonzero(scan.spike_mask)
    if spike_ys.size > 0:
        residuals = scan.residual[spike_ys, spike_xs] - scan.residual_median
        best = int(np.argmax(residuals))
        cy, cx = int(spike_ys[best]), int(spike_xs[best])
        peak_yx: tuple[int, int] | None = (cy, cx)
    else:
        cy, cx = ny // 2, nx // 2
        peak_yx = None

    y0 = max(0, min(cy - size_y // 2, ny - size_y))
    x0 = max(0, min(cx - size_x // 2, nx - size_x))
    return y0, y0 + size_y, x0, x0 + size_x, peak_yx


def _format_flux(value: float, unit: str = "pfu") -> str:
    if not np.isfinite(value):
        return "N/A"
    if value >= 100:
        return f"{value:.1f} {unit}"
    if value >= 10:
        return f"{value:.2f} {unit}"
    return f"{value:.3f} {unit}"


def _plot_row(
    axes_row: np.ndarray,
    scan: DetectedScan,
    flux: dict[str, float],
    row_label: str,
    *,
    zoom_size: int = 100,
) -> None:
    ax_full, ax_zoom = axes_row[0], axes_row[1]
    good_vals = scan.rad[scan.good_mask]
    med_rad = float(np.median(good_vals)) if good_vals.size else 0.0
    scale = max(scan.mad_sigma if np.isfinite(scan.mad_sigma) and scan.mad_sigma > 0 else 0.55, 0.25)
    vmin = med_rad - 3.5 * scale
    vmax = med_rad + 5.5 * scale

    y0, y1, x0, x1, peak_yx = _zoom_window(scan, zoom_size=zoom_size)
    spike_ys, spike_xs = np.nonzero(scan.spike_mask)

    # Full cropped ROI panel
    im_full = ax_full.imshow(scan.rad, cmap="gray", origin="upper", vmin=vmin, vmax=vmax, aspect="equal")
    ax_full.grid(False)
    if spike_ys.size > 0:
        ax_full.scatter(
            spike_xs,
            spike_ys,
            s=42,
            facecolors="none",
            edgecolors="#FF00CC",
            linewidths=1.4,
            label=f">5σ_MAD hits (n={scan.outlier_count_5sig})",
            zorder=4,
        )
    ax_full.add_patch(
        Rectangle(
            (x0, y0),
            x1 - x0,
            y1 - y0,
            fill=False,
            edgecolor="#00E5FF",
            linewidth=1.5,
            linestyle="--",
            label=f"{y1 - y0}×{x1 - x0} px inset",
            zorder=5,
        )
    )
    sza_str = f"SZA = {scan.solar_zenith_deg:.1f}°" if np.isfinite(scan.solar_zenith_deg) else "SZA = N/A"
    ax_full.set_title(
        f"{row_label} — Full ROI\n{scan.timestamp.strftime('%Y-%m-%d %H:%M UTC')} ({sza_str})",
        fontsize=10.5,
    )
    ax_full.set_xlabel("ABI native x pixel (0.5 km)")
    ax_full.set_ylabel("ABI native y pixel (0.5 km)")
    ax_full.legend(loc="lower right", fontsize=8.5)

    # Zoomed 100x100 pixel inset panel
    sub_rad = scan.rad[y0:y1, x0:x1]
    im_zoom = ax_zoom.imshow(
        sub_rad,
        cmap="gray",
        origin="upper",
        vmin=vmin,
        vmax=vmax,
        extent=(x0 - 0.5, x1 - 0.5, y1 - 0.5, y0 - 0.5),
        interpolation="nearest",
        aspect="equal",
    )
    ax_zoom.grid(False)

    in_zoom = (spike_ys >= y0) & (spike_ys < y1) & (spike_xs >= x0) & (spike_xs < x1)
    if np.any(in_zoom):
        ax_zoom.scatter(
            spike_xs[in_zoom],
            spike_ys[in_zoom],
            s=85,
            facecolors="none",
            edgecolors="#FF00CC",
            linewidths=1.8,
            label="Detected >5σ_MAD spike",
            zorder=4,
        )
    if peak_yx is not None and y0 <= peak_yx[0] < y1 and x0 <= peak_yx[1] < x1:
        py, px = peak_yx
        snr = (scan.residual[py, px] - scan.residual_median) / scan.mad_sigma
        ax_zoom.annotate(
            f"+{snr:.1f}σ_MAD",
            xy=(px, py),
            xytext=(min(x1 - 24, px + 8), max(y0 + 12, py - 10)),
            color="#00E5FF",
            fontsize=8.5,
            fontweight="bold",
            bbox={"boxstyle": "round,pad=0.2", "facecolor": "#111111", "edgecolor": "#00E5FF", "alpha": 0.85},
            arrowprops={"arrowstyle": "->", "color": "#00E5FF", "lw": 1.1},
            zorder=6,
        )

    zoom_focus = "Centered on Peak >5σ Hit" if peak_yx is not None else "ROI Center Sub-Frame"
    ax_zoom.set_title(
        f"{row_label} — {y1 - y0}×{x1 - x0} px Inset\n({zoom_focus})",
        fontsize=10.5,
    )
    ax_zoom.set_xlabel("ABI native x pixel")
    ax_zoom.set_ylabel("ABI native y pixel")

    cbar = plt.colorbar(im_zoom, ax=ax_zoom, fraction=0.046, pad=0.03)
    cbar.set_label("C02 Radiance (W m⁻² sr⁻¹ µm⁻¹)", fontsize=8.5)

    res_good = (scan.residual - scan.residual_median)[scan.good_mask]
    max_snr = (
        float(np.nanmax(res_good) / scan.mad_sigma)
        if res_good.size and np.isfinite(scan.mad_sigma) and scan.mad_sigma > 0
        else float("nan")
    )
    max_snr_str = f"+{max_snr:.2f}σ" if np.isfinite(max_snr) else "N/A"
    info_lines = [
        f"UTC: {scan.timestamp.strftime('%Y-%m-%d %H:%M:%S Z')}",
        f"Outliers (>5σ_MAD): {scan.outlier_count_5sig} ({scan.outlier_rate_ppm:.3f} ppm) | Max: {max_snr_str}",
        f"σ_MAD = {scan.mad_sigma:.3f} | >10 MeV: {_format_flux(flux['proton_gt10'])}",
        f">50 MeV: {_format_flux(flux['proton_gt50'])} | >100 MeV: {_format_flux(flux['proton_gt100'])}",
    ]
    ax_zoom.text(
        0.02,
        0.02,
        "\n".join(info_lines),
        transform=ax_zoom.transAxes,
        va="bottom",
        ha="left",
        fontsize=8.0,
        color="#FFFFFF",
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "#10141A", "edgecolor": "#00E5FF", "alpha": 0.88},
        zorder=7,
    )
    _ = im_full


def make_snow_stamp(
    baseline_dir: str | Path = DEFAULT_BASELINE_DIR,
    storm_dir: str | Path = DEFAULT_STORM_DIR,
    swpc_path: str | Path | None = DEFAULT_SWPC_PATH,
    output_path: str | Path = DEFAULT_OUTPUT,
    *,
    zoom_size: int = 100,
    target_utc_hour: float = 7.0,
    min_sza_deg: float = 90.0,
) -> Path:
    """Build the 2x2 quiet-vs-storm nightside C02 detector snow stamp figure."""
    baseline_scan = select_nightside_scan(
        baseline_dir,
        prefer_spikes=False,
        target_utc_hour=target_utc_hour,
        min_sza_deg=min_sza_deg,
    )
    storm_scan = select_nightside_scan(
        storm_dir,
        prefer_spikes=True,
        target_utc_hour=target_utc_hour,
        min_sza_deg=min_sza_deg,
    )

    baseline_flux = lookup_swpc_flux(swpc_path, baseline_scan.timestamp)
    storm_flux = lookup_swpc_flux(swpc_path, storm_scan.timestamp)

    destination = Path(output_path)
    if not destination.is_absolute():
        destination = PROJECT_ROOT / destination
    destination.parent.mkdir(parents=True, exist_ok=True)

    storm_label = f"{storm_scan.timestamp.strftime('%b %Y')} SPE Storm (C02 Night)"
    with plt.style.context(STYLE_PATH):
        fig, axes = plt.subplots(2, 2, figsize=(12.6, 10.2), constrained_layout=True)
        _plot_row(axes[0], baseline_scan, baseline_flux, "Quiet Baseline (C02 Night)", zoom_size=zoom_size)
        _plot_row(axes[1], storm_scan, storm_flux, storm_label, zoom_size=zoom_size)
        fig.suptitle(
            'GOES-16 ABI C02 (0.64 µm, 0.5 km) Nightside Detector "Snow" Visual Stamp\n'
            "3×3 Local-Median High-Pass Filter (>5σ_MAD Positive Outliers on DQF = 0 Pixels)",
            fontsize=12.5,
            fontweight="bold",
        )
        fig.savefig(destination)
        plt.close(fig)

    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render quiet-vs-storm nightside C02 detector snow stamp figure."
    )
    parser.add_argument("--baseline-dir", type=Path, default=DEFAULT_BASELINE_DIR)
    parser.add_argument("--storm-dir", type=Path, default=DEFAULT_STORM_DIR)
    parser.add_argument("--swpc-path", type=Path, default=DEFAULT_SWPC_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--zoom-size", type=int, default=100)
    parser.add_argument("--target-utc-hour", type=float, default=7.0)
    parser.add_argument("--min-sza", type=float, default=90.0)
    args = parser.parse_args(argv)
    try:
        saved = make_snow_stamp(
            baseline_dir=args.baseline_dir,
            storm_dir=args.storm_dir,
            swpc_path=args.swpc_path,
            output_path=args.output,
            zoom_size=args.zoom_size,
            target_utc_hour=args.target_utc_hour,
            min_sza_deg=args.min_sza,
        )
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Saved detector snow stamp figure: {saved}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
