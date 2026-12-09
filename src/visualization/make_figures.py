"""Generate publication figures from metric, SWPC, and statistics exports."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import xarray as xr
from scipy.ndimage import binary_dilation, median_filter

from src.analysis.metrics import compute_outlier_mask


PROJECT_ROOT = Path(__file__).resolve().parents[2]
STYLE_PATH = PROJECT_ROOT / "src" / "visualization" / "plot_style.mplstyle"


def _read_table(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"Required figure input does not exist: {path}")
    return pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path)


def _as_utc(frame: pd.DataFrame, column: str = "time") -> pd.DataFrame:
    result = frame.copy()
    result[column] = pd.to_datetime(result[column], utc=True)
    return result


def _wilson_interval(successes: int, trials: int) -> tuple[float, float]:
    if trials < 1:
        return float("nan"), float("nan")
    z = 1.959963984540054
    proportion = successes / trials
    denominator = 1 + z * z / trials
    center = (proportion + z * z / (2 * trials)) / denominator
    half_width = z * np.sqrt(
        proportion * (1 - proportion) / trials + z * z / (4 * trials * trials)
    ) / denominator
    return max(0.0, center - half_width), min(1.0, center + half_width)


def _measure_empirical_recovery(
    metrics: pd.DataFrame,
    processed_root: Path,
    *,
    random_state: int = 42,
    trials_per_scan: int = 24,
) -> tuple[pd.DataFrame, dict[str, float], tuple[np.ndarray, tuple[int, int], float]]:
    rng = np.random.default_rng(random_state)
    amplitudes = np.arange(2, 16, dtype=float)
    curve_counts = {
        (band, morphology, amplitude): [0, 0]
        for band in ("C02", "C13")
        for morphology in ("single_pixel", "two_by_two")
        for amplitude in amplitudes
    }
    false_positive_rates: dict[str, list[float]] = {"C02": [], "C13": []}
    representative = None

    baseline = metrics[
        (metrics["event"] == "baseline") & (metrics["satellite"] == "G16")
    ]
    for band in ("C02", "C13"):
        selected = baseline[baseline["band"] == band]
        if band == "C02":
            selected = selected[selected["is_nightside"].fillna(False).astype(bool)]
        if selected.empty:
            raise ValueError(f"No baseline G16 {band} scans are available for recovery testing")
        directory = processed_root / "baseline" / "G16" / band
        files = {}
        for path in directory.glob("*.nc"):
            with xr.open_dataset(path, engine="h5netcdf") as dataset:
                stamp = pd.Timestamp(np.asarray(dataset["t"].values).reshape(-1)[0])
            if stamp.tzinfo is None:
                stamp = stamp.tz_localize("UTC")
            else:
                stamp = stamp.tz_convert("UTC")
            files[stamp] = path
        if not files:
            raise FileNotFoundError(f"No baseline scan NetCDF files found in {directory}")

        for row in selected.itertuples(index=False):
            timestamp = pd.Timestamp(row.time)
            path = files.get(timestamp)
            if path is None:
                raise FileNotFoundError(
                    f"No baseline {band} scan matches exported time {timestamp} in {directory}"
                )
            with xr.open_dataset(path, engine="h5netcdf") as dataset:
                radiance = np.asarray(dataset["Rad"].values, dtype=np.float32)
                dqf = np.asarray(dataset["DQF"].values)
            good = np.isfinite(radiance) & np.isfinite(dqf) & (dqf == 0)
            mask, mad_sigma = compute_outlier_mask(radiance, dqf)
            good_count = int(good.sum())
            if good_count == 0 or not np.isfinite(mad_sigma) or mad_sigma <= 0:
                continue
            false_positive_rates[band].append(float(mask.sum() / good_count * 1e6))
            if representative is None and band == "C13":
                representative = (radiance, mask, mad_sigma)

            fill_value = float(np.median(radiance[good]))
            local = median_filter(
                np.where(good, radiance, fill_value), size=3, mode="nearest"
            )
            residual = radiance - local
            residual_center = float(np.median(residual[good]))
            standardized = (residual - residual_center) / mad_sigma
            clear = ~binary_dilation(mask, structure=np.ones((5, 5), dtype=bool))

            single_candidates = np.argwhere(good & clear)
            block_good = (
                good[:-1, :-1] & good[1:, :-1]
                & good[:-1, 1:] & good[1:, 1:]
            )
            block_clear = (
                clear[:-1, :-1] & clear[1:, :-1]
                & clear[:-1, 1:] & clear[1:, 1:]
            )
            block_candidates = np.argwhere(block_good & block_clear)
            for morphology, candidates in (
                ("single_pixel", single_candidates),
                ("two_by_two", block_candidates),
            ):
                if candidates.size == 0:
                    continue
                chosen = rng.choice(
                    len(candidates),
                    size=min(trials_per_scan, len(candidates)),
                    replace=False,
                )
                locations = candidates[chosen]
                for amplitude in amplitudes:
                    for y, x in locations:
                        if morphology == "single_pixel":
                            recovered = standardized[y, x] + amplitude > 5.0
                        else:
                            recovered = bool(np.all(
                                standardized[y:y + 2, x:x + 2] + amplitude > 5.0
                            ))
                        counts = curve_counts[(band, morphology, amplitude)]
                        counts[0] += int(recovered)
                        counts[1] += 1

    if representative is None:
        raise ValueError("No valid baseline G16 C13 scan available for the Figure 1 example")
    curve_rows = []
    for (band, morphology, amplitude), (successes, trials) in curve_counts.items():
        low, high = _wilson_interval(successes, trials)
        curve_rows.append({
            "band": band,
            "morphology": morphology,
            "amplitude_sigma": amplitude,
            "recovered_injections": successes,
            "injection_trials": trials,
            "detection_efficiency": successes / trials if trials else np.nan,
            "ci_low": low,
            "ci_high": high,
        })
    rates = {
        band: float(np.mean(values)) if values else float("nan")
        for band, values in false_positive_rates.items()
    }
    for row in curve_rows:
        row["baseline_fpr_scan_mean_ppm"] = rates[row["band"]]
        row["baseline_scans"] = len(false_positive_rates[row["band"]])
    return pd.DataFrame(curve_rows), rates, representative


def _load_saved_recovery(
    recovery_path: Path,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Load tracked empirical recovery curves when baseline NetCDFs are absent."""
    required = {
        "band", "morphology", "amplitude_sigma",
        "detection_efficiency", "ci_low", "ci_high",
        "baseline_fpr_scan_mean_ppm",
    }
    curve = _read_table(recovery_path)
    if missing := required - set(curve.columns):
        raise ValueError(
            f"Saved recovery CSV missing columns: {', '.join(sorted(missing))}"
        )
    rates: dict[str, float] = {}
    for band in ("C02", "C13"):
        band_rows = curve[curve["band"] == band]
        if band_rows.empty:
            raise ValueError(f"Saved recovery CSV has no rows for {band}")
        rates[band] = float(band_rows["baseline_fpr_scan_mean_ppm"].iloc[0])
    return curve, rates


def _synthetic_c13_representative() -> tuple[np.ndarray, np.ndarray, float]:
    """Deterministic fallback C13 thermal-gradient patch for clean checkouts."""
    rng = np.random.default_rng(7)
    y_grad = np.linspace(80.0, 95.0, 64)[:, None]
    x_grad = np.linspace(-2.0, 2.0, 64)[None, :]
    patch = (y_grad + x_grad + rng.normal(0.0, 0.12, size=(64, 64))).astype(np.float32)
    mask, mad_sigma = compute_outlier_mask(patch, np.zeros(patch.shape, dtype=np.int8))
    return patch, mask, float(mad_sigma if np.isfinite(mad_sigma) and mad_sigma > 0 else 0.12)


def _save_roi_synthetic(
    metrics: pd.DataFrame,
    processed_root: Path,
    output: Path,
    recovery_output: Path,
    *,
    recovery_input: Path | None = None,
) -> None:
    computed_fresh = False
    panel_title = "Baseline C13 scan + injection"
    try:
        curve, false_positive_rates, representative = _measure_empirical_recovery(
            metrics, processed_root
        )
        computed_fresh = True
    except FileNotFoundError:
        cached = recovery_input or recovery_output
        if not cached.is_file():
            raise
        curve, false_positive_rates = _load_saved_recovery(cached)
        representative = _synthetic_c13_representative()
        panel_title = "Synthetic C13 gradient + injection"
    bounds = ["roi_lon_min", "roi_lon_max", "roi_lat_min", "roi_lat_max"]
    roi = metrics.dropna(subset=bounds).drop_duplicates(bounds)
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.9), constrained_layout=True)
    for i, (west, east, south, north) in enumerate(roi[bounds].itertuples(index=False, name=None)):
        color = ["#0072B2", "#D55E00"][i % 2]
        axes[0].add_patch(plt.Rectangle((west, south), east-west, north-south,
                                        edgecolor=color, facecolor=color + "18", lw=2))
        axes[0].text((west+east)/2, (north+south)/2, f"{abs((west+east)/2):g}°W",
                     ha="center", va="center", color=color, weight="bold")
    if not roi.empty:
        axes[0].set_xlim(roi.roi_lon_min.min()-2, roi.roi_lon_max.max()+2)
        axes[0].set_ylim(roi.roi_lat_min.min()-3, roi.roi_lat_max.max()+3)
    axes[0].set(xlabel="Longitude (°)", ylabel="Latitude (°)", title="Pacific study regions")
    radiance, _, mad_sigma = representative
    center_y, center_x = np.array(radiance.shape) // 2
    y0, x0 = max(0, center_y - 32), max(0, center_x - 32)
    patch = radiance[y0:y0 + 64, x0:x0 + 64].copy()
    target_y, target_x = min(32, patch.shape[0] - 2), min(32, patch.shape[1] - 2)
    patch[target_y:target_y + 2, target_x:target_x + 2] += 8 * mad_sigma
    finite_patch = patch[np.isfinite(patch)]
    vmin, vmax = np.percentile(finite_patch, [2, 99.5])
    axes[1].imshow(patch, cmap="gray", origin="lower", vmin=vmin, vmax=vmax)
    axes[1].scatter(
        [target_x + 0.5], [target_y + 0.5], s=150,
        facecolors="none", edgecolors="#E69F00", lw=2,
        label="+8σ 2×2 injection",
    )
    axes[1].grid(False)
    axes[1].set_title(panel_title)
    axes[1].set_xlabel("Native-grid x pixel")
    axes[1].set_ylabel("Native-grid y pixel")
    axes[1].legend()
    palette = {"C02": "#0072B2", "C13": "#D55E00"}
    labels = {
        ("single_pixel", "C02"): "C02 single pixel",
        ("two_by_two", "C02"): "C02 2×2",
        ("single_pixel", "C13"): "C13 single pixel",
        ("two_by_two", "C13"): "C13 2×2",
    }
    for (morphology, band), group in curve.groupby(["morphology", "band"], sort=True):
        axes[2].errorbar(
            group["amplitude_sigma"],
            group["detection_efficiency"],
            yerr=[
                np.maximum(
                    0.0, group["detection_efficiency"] - group["ci_low"]
                ),
                np.maximum(
                    0.0, group["ci_high"] - group["detection_efficiency"]
                ),
            ],
            marker="o",
            markersize=3,
            linewidth=1.2,
            capsize=2,
            color=palette[band],
            linestyle="-" if morphology == "single_pixel" else "--",
            label=labels[(morphology, band)],
        )
    axes[2].set(
        xlabel="Injected amplitude (scan MAD σ)",
        ylabel="Recovered injections",
        title="Empirical recovery (95% Wilson CI)",
        ylim=(-0.05, 1.05),
    )
    axes[2].legend(fontsize=7, loc="lower right")
    axes[2].text(
        0.02, 0.98,
        "Baseline detections/scan (ppm)\n"
        f"C02: {false_positive_rates['C02']:.1f}   "
        f"C13: {false_positive_rates['C13']:.1f}",
        transform=axes[2].transAxes,
        va="top",
        fontsize=7,
        bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "none"},
    )
    if computed_fresh:
        recovery_output.parent.mkdir(parents=True, exist_ok=True)
        curve.to_csv(recovery_output, index=False, na_rep="")
    fig.savefig(output / "figure_1_method_and_injection.png")
    plt.close(fig)


def _event_flux(event: pd.DataFrame, flux: pd.DataFrame) -> pd.DataFrame:
    """Restrict the archive to the UTC cadence bins represented by Event 1."""
    if event.empty:
        raise ValueError("Event 1 metrics are required for the time series")
    start = event["time"].min().floor("10min")
    stop = event["time"].max().floor("10min") + pd.Timedelta(minutes=10)
    flux = _as_utc(flux).sort_values("time")
    selected = flux[(flux["time"] >= start) & (flux["time"] < stop)]
    if selected.empty:
        raise ValueError("No space-weather observations overlap Event 1")
    return selected


def _save_event_timeseries(metrics: pd.DataFrame, flux: pd.DataFrame, output: Path) -> None:
    event = metrics[metrics["event"] == "event_1"]
    flux = _event_flux(event, flux)
    fig, axes = plt.subplots(3, 1, figsize=(11, 6.3), sharex=True, constrained_layout=True)
    xrs = flux.set_index("time")["xrsb_flux"].where(lambda values: values > 0)
    axes[0].plot(xrs.index, xrs, color="#D55E00", label="XRS-B")
    axes[0].set_yscale("log")
    axes[0].set_ylabel("X-ray flux\n(W m⁻²)")
    axes[0].legend()
    for band, color in (("C13", "#009E73"), ("C02", "#0072B2")):
        selected = event[(event["satellite"] == "G16") & (event["band"] == band)]
        if band == "C02":
            selected = selected[selected["is_nightside"].fillna(False).astype(bool)]
        axes[1].plot(selected["time"], selected["outlier_rate_ppm"], marker=".", ms=3,
                     color=color, label=f"G16 {band}")
    axes[1].set_ylabel("Outliers (ppm)")
    axes[1].legend()
    for predictor, color in (("proton_gt10", "#E69F00"), ("proton_gt50", "#56B4E9"),
                             ("proton_gt100", "#CC79A7")):
        values = flux[predictor].where(lambda x: x > 0)
        axes[2].plot(flux["time"], values, label=f">{predictor[9:]} MeV", color=color)
    axes[2].set_yscale("log")
    axes[2].set_ylabel("Estimated proton\nflux (pfu)")
    axes[2].xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, 4)))
    axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%H:%M"))
    axes[2].set_xlabel("UTC")
    axes[2].set_xlim(flux.time.min(), flux.time.max())
    axes[2].legend(ncol=3, fontsize=8)
    fig.savefig(output / "figure_2_event1_timeseries.png")
    plt.close(fig)


def _save_event_comparison(metrics: pd.DataFrame, stats: pd.DataFrame, output: Path) -> None:
    rows = stats[
        (stats["satellite"] == "G16") & (stats["band"] == "C13")
        & (stats["predictor"] == "proton_gt10")
    ].sort_values("event")
    fig, ax = plt.subplots(figsize=(8, 4.5), constrained_layout=True)
    if not rows.empty:
        x = np.arange(len(rows))
        mean = rows["metric_mean_ppm"].to_numpy(float)
        low = rows["metric_mean_ci_low_ppm"].to_numpy(float)
        high = rows["metric_mean_ci_high_ppm"].to_numpy(float)
        for idx, name in enumerate(rows["event"]):
            color = "#D55E00" if name == "event_1" else "#007D60"
            ax.errorbar(idx, mean[idx], yerr=[[mean[idx]-low[idx]], [high[idx]-mean[idx]]],
                        fmt="o", ms=7, lw=2, capsize=5, color=color)
            ax.annotate(f"{mean[idx]:,.0f}", (idx, high[idx]), xytext=(0, 9),
                        textcoords="offset points", ha="center", weight="bold", color=color)
        ax.margins(x=0.13, y=0.18)
        labels = {"baseline": "Quiet", "control_flare": "Flare control"}
        ax.set_xticks(x, [labels.get(v, v.replace("_", " ").capitalize()) for v in rows.event])
        ax.yaxis.set_major_formatter("{x:,.0f}")
    ax.set_ylabel("C13 outlier rate (ppm)")
    ax.set_title("GOES-16 C13 means and 95% block-bootstrap intervals")
    fig.savefig(output / "figure_3_event_comparison.png")
    plt.close(fig)


def _save_cross_validation(metrics: pd.DataFrame, stats: pd.DataFrame, output: Path) -> None:
    event = metrics[(metrics["event"] == "event_1") & (metrics["band"] == "C13")]
    g16 = event[event["satellite"] == "G16"][["time", "outlier_rate_ppm"]]
    g18 = event[event["satellite"] == "G18"][["time", "outlier_rate_ppm"]]
    paired = pd.merge_asof(
        _as_utc(g16.sort_values("time")), _as_utc(g18.sort_values("time")),
        on="time", direction="nearest", tolerance=pd.Timedelta("5min"),
        suffixes=("_g16", "_g18"),
    ).dropna()
    summary = stats[
        (stats["event"] == "event_1") & (stats["band"] == "C13")
        & (stats["satellite"] == "G16")
    ]
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), constrained_layout=True)
    axes[0].scatter(paired["outlier_rate_ppm_g16"], paired["outlier_rate_ppm_g18"], s=18)
    axes[0].set(xlabel="G16 outlier rate (ppm)", ylabel="G18 outlier rate (ppm)",
                title="Co-temporal C13 scans")
    if not summary.empty:
        labels = {"xrsb_flux": "XRS-B", "proton_gt10": ">10", "proton_gt50": ">50", "proton_gt100": ">100"}
        axes[1].bar(summary["predictor"].replace(labels), summary["peak_correlation"],
                    color=["#D55E00" if v == "xrsb_flux" else "#0072B2" for v in summary.predictor])
        axes[1].axhline(0, color="#1F2328", lw=1)
        axes[1].set(ylabel="Signed Pearson r", ylim=(-1, 1), xlabel="X-rays and proton thresholds (MeV)")
    axes[1].set_title("G16 C13 at selected lags")
    fig.savefig(output / "figure_4_cross_validation_and_lags.png")
    plt.close(fig)


def make_figures(
    exports_dir: str | Path = "data/exports",
    output_dir: str | Path = "figures",
    *,
    flux_path: str | Path = PROJECT_ROOT / "data" / "swpc" / "goes16_swpc_flux.parquet",
    processed_root: str | Path = PROJECT_ROOT / "data" / "processed",
    recovery_output: str | Path | None = None,
) -> list[Path]:
    """Generate the four project figures using exported metrics and SWPC data."""
    exports = Path(exports_dir)
    if not exports.is_absolute():
        exports = PROJECT_ROOT / exports
    output = Path(output_dir)
    if not output.is_absolute():
        output = PROJECT_ROOT / output
    output.mkdir(parents=True, exist_ok=True)
    metrics_path = exports / "all_events_metrics.parquet"
    if not metrics_path.is_file():
        metrics_path = exports / "all_events_metrics.csv"
    metrics = _read_table(metrics_path)
    stats = _read_table(exports / "stats_summary.csv")
    flux_source = Path(flux_path)
    if not flux_source.is_absolute():
        flux_source = PROJECT_ROOT / flux_source
    processed = Path(processed_root)
    if not processed.is_absolute():
        processed = PROJECT_ROOT / processed
    recovery_dest = Path(recovery_output) if recovery_output is not None else exports / "empirical_spike_recovery.csv"
    if not recovery_dest.is_absolute():
        recovery_dest = PROJECT_ROOT / recovery_dest
    flux = _read_table(flux_source)
    metrics = _as_utc(metrics)
    plt.style.use(STYLE_PATH)
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                         "xtick.minor.visible": False, "ytick.minor.visible": False})
    _save_roi_synthetic(
        metrics,
        processed,
        output,
        recovery_dest,
        recovery_input=exports / "empirical_spike_recovery.csv",
    )
    _save_event_timeseries(metrics, flux, output)
    _save_event_comparison(metrics, stats, output)
    _save_cross_validation(metrics, stats, output)
    return sorted(output.glob("figure_*.png"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Dr. Equator publication figures.")
    parser.add_argument("--exports-dir", type=Path, default=PROJECT_ROOT / "data" / "exports")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "figures")
    parser.add_argument(
        "--flux", type=Path,
        default=PROJECT_ROOT / "data" / "swpc" / "goes16_swpc_flux.parquet",
    )
    parser.add_argument(
        "--processed-root", type=Path, default=PROJECT_ROOT / "data" / "processed"
    )
    parser.add_argument(
        "--recovery-output", type=Path, default=None,
        help="Optional CSV path for recomputed empirical recovery curves",
    )
    args = parser.parse_args(argv)
    try:
        figures = make_figures(
            args.exports_dir, args.output_dir,
            flux_path=args.flux, processed_root=args.processed_root,
            recovery_output=args.recovery_output,
        )
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Generated {len(figures)} figures:")
    for figure in figures:
        print(figure)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
