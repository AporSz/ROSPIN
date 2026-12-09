"""Render Figure 6: nightside C02 ADC fixed-pattern de-striping diagnostic."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from src.analysis.metrics import destripe_dark_frame
from src.visualization.make_snow_stamp import (
    DEFAULT_BASELINE_DIR,
    DEFAULT_STORM_DIR,
    STYLE_PATH,
    _zoom_window,
    detect_positive_spikes,
    select_nightside_scan,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = PROJECT_ROOT / "figures" / "figure_6_destripe_diagnostic.png"


def _column_profile(rad: np.ndarray, good: np.ndarray) -> np.ndarray:
    count = good.sum(axis=0)
    sums = np.where(good, rad, 0.0).sum(axis=0)
    med = float(np.median(rad[good])) if np.any(good) else 0.0
    means = np.where(count > 0, sums / np.maximum(count, 1), np.nan)
    return means - med


def _max_snr(det: dict) -> float:
    good = det["good_mask"]
    mad = det["mad_sigma"]
    if not np.any(good) or not np.isfinite(mad) or mad <= 0:
        return float("nan")
    res = (det["residual"] - det["residual_median"])[good]
    return float(np.nanmax(res) / mad)


def make_destripe_figure(
    baseline_dir: str | Path = DEFAULT_BASELINE_DIR,
    storm_dir: str | Path = DEFAULT_STORM_DIR,
    output_path: str | Path = DEFAULT_OUTPUT,
    *,
    zoom_size: int = 100,
) -> Path:
    """Compare raw vs. sigma-clipped de-striped nightside C02 scans."""
    baseline = select_nightside_scan(baseline_dir, prefer_spikes=False)
    storm = select_nightside_scan(storm_dir, prefer_spikes=True)

    destination = Path(output_path)
    if not destination.is_absolute():
        destination = PROJECT_ROOT / destination
    destination.parent.mkdir(parents=True, exist_ok=True)

    with plt.style.context(STYLE_PATH):
        fig, axes = plt.subplots(2, 3, figsize=(14.0, 8.6), constrained_layout=True)

        for row_idx, (label, scan) in enumerate((
            ("Quiet Baseline (2024-05-02 07:05 UTC)", baseline),
            ("May 11 Storm (2024-05-11 06:05 UTC)", storm),
        )):
            raw_det = detect_positive_spikes(scan.rad, scan.dqf)
            clean_rad = destripe_dark_frame(scan.rad, scan.dqf)
            clean_det = detect_positive_spikes(clean_rad, scan.dqf)

            y0, y1, x0, x1, peak_yx = _zoom_window(scan, zoom_size=zoom_size)
            raw_prof = _column_profile(scan.rad, scan.good_mask)
            clean_prof = _column_profile(clean_rad, scan.good_mask)

            # Column 0: Column-mean fixed-pattern readout bias profile inside zoom
            ax_prof = axes[row_idx, 0]
            xs = np.arange(x0, x1)
            ax_prof.plot(xs, raw_prof[x0:x1], color="#D55E00", lw=1.2, label="Raw column bias")
            ax_prof.plot(xs, clean_prof[x0:x1], color="#0072B2", lw=1.3, label="After de-striping")
            ax_prof.axhline(0.0, color="#57606a", lw=0.8, ls="--")
            ax_prof.set_title(f"{label}\nColumn Readout Bias Profile", fontsize=10)
            ax_prof.set_xlabel("ABI native x pixel")
            ax_prof.set_ylabel("Col mean - scene med")
            ax_prof.legend(loc="upper right", fontsize=8)
            raw_col_std = float(np.nanstd(raw_prof))
            clean_col_std = float(np.nanstd(clean_prof))
            ax_prof.text(
                0.02, 0.04,
                f"Full-ROI col bias std:\nRaw: {raw_col_std:.4f} -> Clean: {clean_col_std:.4f}",
                transform=ax_prof.transAxes,
                fontsize=8,
                bbox={"facecolor": "white", "alpha": 0.85, "edgecolor": "#d0d7de"},
            )

            med_rad = float(np.median(scan.rad[scan.good_mask]))
            vmin = med_rad - 3.5 * raw_det["mad_sigma"]
            vmax = med_rad + 5.5 * raw_det["mad_sigma"]

            for col_idx, (stage_title, arr, det) in enumerate((
                ("Raw 100×100 px Inset", scan.rad, raw_det),
                ("De-Striped 100×100 px Inset", clean_rad, clean_det),
            ), start=1):
                ax = axes[row_idx, col_idx]
                sub = arr[y0:y1, x0:x1]
                im = ax.imshow(
                    sub,
                    cmap="gray",
                    origin="upper",
                    vmin=vmin,
                    vmax=vmax,
                    extent=(x0 - 0.5, x1 - 0.5, y1 - 0.5, y0 - 0.5),
                    interpolation="nearest",
                    aspect="equal",
                )
                ax.grid(False)
                sy, sx = np.nonzero(det["spike_mask"])
                in_box = (sy >= y0) & (sy < y1) & (sx >= x0) & (sx < x1)
                if np.any(in_box):
                    ax.scatter(
                        sx[in_box], sy[in_box],
                        s=85, facecolors="none", edgecolors="#FF00CC", linewidths=1.8, zorder=4,
                    )
                snr = _max_snr(det)
                ax.set_title(f"{stage_title}", fontsize=10)
                ax.set_xlabel("ABI native x pixel")
                ax.set_ylabel("ABI native y pixel")
                ax.text(
                    0.02, 0.03,
                    f"σ_MAD = {det['mad_sigma']:.4f}\n"
                    f"Hits (>5σ) = {det['outlier_count_5sig']} | Max = +{snr:.2f}σ",
                    transform=ax.transAxes,
                    fontsize=8.2,
                    color="#FFFFFF",
                    bbox={"boxstyle": "round,pad=0.3", "facecolor": "#10141A", "edgecolor": "#00E5FF", "alpha": 0.88},
                )
                if col_idx == 2:
                    cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
                    cbar.set_label("C02 Radiance (W m⁻² sr⁻¹ µm⁻¹)", fontsize=8)

        fig.suptitle(
            "Nightside GOES-16 C02 Fixed-Pattern Readout De-Striping Diagnostic\n"
            "Sigma-Clipped Column & Row Offset Subtraction Prior to 3×3 Local-Median MAD Filtering",
            fontsize=12,
            fontweight="bold",
        )
        fig.savefig(destination)
        plt.close(fig)

    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render Figure 6 C02 de-striping diagnostic.")
    parser.add_argument("--baseline-dir", type=Path, default=DEFAULT_BASELINE_DIR)
    parser.add_argument("--storm-dir", type=Path, default=DEFAULT_STORM_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--zoom-size", type=int, default=100)
    args = parser.parse_args(argv)
    try:
        saved = make_destripe_figure(
            args.baseline_dir, args.storm_dir, args.output, zoom_size=args.zoom_size
        )
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Saved de-striping diagnostic figure: {saved}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
