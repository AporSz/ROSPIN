"""Unit tests for the shared Matplotlib publication style template."""

from pathlib import Path
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


STYLE_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "visualization"
    / "plot_style.mplstyle"
)


def test_plot_style_loads_cleanly_without_warnings():
    assert STYLE_PATH.is_file()
    assert STYLE_PATH.stat().st_size > 0

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with plt.style.context(STYLE_PATH):
            colors = plt.rcParams["axes.prop_cycle"].by_key()["color"]
            assert len(colors) >= 6
            assert plt.rcParams["axes.grid"] is True
            assert plt.rcParams["savefig.dpi"] == 300.0

    bad_warnings = [w for w in caught if "Bad key" in str(w.message) or "Duplicate" in str(w.message)]
    assert not bad_warnings


def test_plot_style_renders_multipanel_and_twinx_figure(tmp_path):
    x = np.linspace(0.0, 24.0, 50)
    y_flux = np.exp(-0.5 * ((x - 12.0) / 2.0) ** 2) * 100.0 + 1.0
    y_ppm = np.maximum(0.0, (x - 8.0) * 3.0)

    out_png = tmp_path / "style_smoke_test.png"
    with plt.style.context(STYLE_PATH):
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 5), sharex=True, constrained_layout=True)
        ax1.plot(x, y_flux, label=">10 MeV Proton Flux")
        ax1.set_yscale("log")
        ax1.set_ylabel("Flux (pfu)")
        ax1.legend(loc="upper right")

        ax2_twin = ax2.twinx()
        ax2.plot(x, y_ppm, label=">5σ Outliers (ppm)")
        ax2_twin.plot(x, np.full_like(x, 0.55), ls="--", label="MAD Noise")
        ax2.set_xlabel("UTC Hours")
        ax2.set_ylabel("Outliers (ppm)")
        ax2_twin.set_ylabel("MAD Noise")

        fig.savefig(out_png)
        plt.close(fig)

    assert out_png.is_file()
    assert out_png.stat().st_size > 5_000
