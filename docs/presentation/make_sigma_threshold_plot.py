"""Plot detection efficiency vs injected amplitude to motivate the 5-sigma threshold.

Reads the tracked empirical recovery export and draws recovery curves for both
bands and morphologies, with the 5-sigma detection threshold marked. The plot
shows why 5 sigma is the trigger: below it recovery falls off and noise leaks in,
and by +8 sigma the detector recovers essentially every injected spike.

Output is written into docs/presentation/ only; no tracked figures or exports
are modified.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = PROJECT_ROOT / "data" / "exports" / "empirical_spike_recovery.csv"
STYLE_PATH = PROJECT_ROOT / "src" / "visualization" / "plot_style.mplstyle"
OUT_PATH = Path(__file__).resolve().parent / "sigma_threshold_recovery.png"

THRESHOLD_SIGMA = 5.0

SERIES = [
    ("C02", "single_pixel", "C02 single pixel", "0072B2", "o", "-"),
    ("C02", "two_by_two", "C02 2x2 cluster", "0072B2", "s", "--"),
    ("C13", "single_pixel", "C13 single pixel", "D55E00", "o", "-"),
    ("C13", "two_by_two", "C13 2x2 cluster", "D55E00", "s", "--"),
]


def make_plot() -> Path:
    plt.style.use(str(STYLE_PATH))
    data = pd.read_csv(CSV_PATH)

    fig, ax = plt.subplots(figsize=(9, 5.5))

    for band, morph, label, color, marker, ls in SERIES:
        sub = data[(data["band"] == band) & (data["morphology"] == morph)]
        sub = sub.sort_values("amplitude_sigma")
        ax.plot(
            sub["amplitude_sigma"],
            sub["detection_efficiency"] * 100.0,
            label=label,
            color=f"#{color}",
            marker=marker,
            linestyle=ls,
        )

    ax.axvline(
        THRESHOLD_SIGMA,
        color="#000000",
        linewidth=1.3,
        linestyle=":",
        zorder=1,
    )
    ax.annotate(
        "5 sigma detection threshold",
        xy=(THRESHOLD_SIGMA, 50),
        xytext=(THRESHOLD_SIGMA + 0.4, 40),
        fontsize=9.5,
        color="#000000",
    )

    ax.set_xlabel("Injected spike amplitude (scan-MAD sigma)")
    ax.set_ylabel("Detection efficiency (%)")
    ax.set_title("Empirical spike recovery vs. amplitude on baseline GOES-16 scenes")
    ax.set_ylim(-3, 103)
    ax.set_xlim(2, 15)
    ax.legend(loc="lower right")

    fig.savefig(OUT_PATH, dpi=300)
    plt.close(fig)
    return OUT_PATH


def main(argv: list[str] | None = None) -> int:
    print("wrote", make_plot())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
