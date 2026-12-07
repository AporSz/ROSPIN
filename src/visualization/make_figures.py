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


def _save_roi_synthetic(metrics: pd.DataFrame, output: Path) -> None:
    rng = np.random.default_rng(42)
    center = (32, 32)
    amplitudes = np.arange(3, 11)
    recovered = []
    for amplitude in amplitudes:
        detections = 0
        for _ in range(20):
            image = rng.normal(0, 0.55, (64, 64))
            y, x = rng.integers(8, 56, size=2)
            image[y, x] += amplitude * 0.55
            local = image[y, x] - np.median(image[y-1:y+2, x-1:x+2])
            # The displayed sensitivity curve is the injected signal's nominal
            # standardized amplitude, not a result inferred from storm data.
            detections += local > 5 * 0.55
        recovered.append(detections / 20)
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
    patch = rng.normal(0, 0.55, (64, 64))
    patch[center] += 8 * 0.55
    axes[1].imshow(patch, cmap="gray", origin="lower")
    axes[1].scatter([center[1]], [center[0]], s=150, facecolors="none", edgecolors="#E69F00", lw=2, label="+8σ injection")
    axes[1].grid(False)
    axes[1].set_title("Synthetic single-pixel injection")
    axes[1].set_xlabel("Native-grid x pixel")
    axes[1].set_ylabel("Native-grid y pixel")
    axes[1].legend()
    axes[2].plot(amplitudes, recovered, marker="o")
    axes[2].set(
        xlabel="Injected amplitude (σ)",
        ylabel="Fraction above 5σ",
        title="20 trials per amplitude",
        ylim=(-0.05, 1.05),
    )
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
    flux = _read_table(flux_source)
    metrics = _as_utc(metrics)
    plt.style.use(STYLE_PATH)
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                         "xtick.minor.visible": False, "ytick.minor.visible": False})
    _save_roi_synthetic(metrics, output)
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
    args = parser.parse_args(argv)
    try:
        figures = make_figures(args.exports_dir, args.output_dir, flux_path=args.flux)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Generated {len(figures)} figures:")
    for figure in figures:
        print(figure)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
