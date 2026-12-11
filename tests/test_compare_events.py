"""Offline unit tests for formal event-vs-control comparisons."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.analysis.compare_events import compare_events_dataframe, main


def _make_ar1_series(
    rng: np.random.Generator,
    n: int,
    mean: float,
    rho: float = 0.6,
    sigma: float = 1.0,
) -> np.ndarray:
    """Generate a stationary AR(1) series with a specified marginal mean."""
    eps = rng.normal(0.0, sigma * np.sqrt(1.0 - rho**2), size=n)
    x = np.empty(n, dtype=float)
    x[0] = rng.normal(0.0, sigma)
    for idx in range(1, n):
        x[idx] = rho * x[idx - 1] + eps[idx]
    return x + mean


def _build_synthetic_scans(
    rng: np.random.Generator,
    event_shift: float,
    n_scans: int = 96,
) -> pd.DataFrame:
    """Create a synthetic scan table with baseline and event_1 for G16 C13 & C02."""
    times = pd.date_range("2024-05-01T00:00:00Z", periods=n_scans, freq="10min")
    rows: list[dict[str, object]] = []

    for band in ("C13", "C02"):
        ctrl_vals = _make_ar1_series(rng, n=n_scans, mean=10.0, rho=0.5, sigma=1.2)
        ev_vals = _make_ar1_series(rng, n=n_scans, mean=10.0 + event_shift, rho=0.5, sigma=1.2)

        for t, val in zip(times, ctrl_vals):
            rows.append(
                {
                    "time": t,
                    "satellite": "G16",
                    "band": band,
                    "event": "baseline",
                    "is_nightside": True,
                    "outlier_rate_ppm": float(val),
                }
            )
        for t, val in zip(times, ev_vals):
            rows.append(
                {
                    "time": t,
                    "satellite": "G16",
                    "band": band,
                    "event": "event_1",
                    "is_nightside": True,
                    "outlier_rate_ppm": float(val),
                }
            )

    return pd.DataFrame(rows)


def test_known_mean_shift_recovered() -> None:
    """Block-bootstrap CI and permutation test recover a true positive shift."""
    rng = np.random.default_rng(12345)
    true_shift = 4.5
    df = _build_synthetic_scans(rng, event_shift=true_shift, n_scans=120)

    res = compare_events_dataframe(
        df,
        storm_events=("event_1",),
        control_events=("baseline",),
        block_len=6,
        n_boot=400,
        n_perm=400,
        seed=12345,
    )

    assert len(res) == 2
    for row in res.itertuples():
        assert row.ci_low <= true_shift <= row.ci_high
        assert row.ci_low > 0.0
        assert row.p_value < 0.05
        assert row.p_value <= row.q_value <= 1.0


def test_null_fixture_ci_contains_zero() -> None:
    """Under zero true shift, difference CIs cover zero and q-values stay non-significant."""
    rng = np.random.default_rng(98765)
    df = _build_synthetic_scans(rng, event_shift=0.0, n_scans=120)

    res = compare_events_dataframe(
        df,
        storm_events=("event_1",),
        control_events=("baseline",),
        block_len=6,
        n_boot=400,
        n_perm=400,
        seed=98765,
    )

    assert len(res) == 2
    for row in res.itertuples():
        assert row.ci_low <= 0.0 <= row.ci_high
        assert row.q_value > 0.05


def test_c02_nightside_filter_and_cli_export(tmp_path: Path) -> None:
    """Daytime C02 spikes are excluded via is_nightside and CLI writes only to target CSV."""
    rng = np.random.default_rng(2026)
    df = _build_synthetic_scans(rng, event_shift=0.0, n_scans=60)

    # Inject huge daytime spikes into event_1 C02 with is_nightside=False
    daytime_rows = pd.DataFrame(
        {
            "time": pd.date_range("2024-05-11T14:00:00Z", periods=20, freq="10min"),
            "satellite": "G16",
            "band": "C02",
            "event": "event_1",
            "is_nightside": False,
            "outlier_rate_ppm": np.full(20, 50000.0),
        }
    )
    full_df = pd.concat([df, daytime_rows], ignore_index=True)

    exports_dir = tmp_path / "exports"
    exports_dir.mkdir()
    full_df.to_parquet(exports_dir / "scan_metrics.parquet", index=False)

    out_csv = exports_dir / "experimental" / "event_vs_control.csv"
    rc = main(
        [
            "--exports-dir",
            str(exports_dir),
            "--output",
            str(out_csv),
            "--n-boot",
            "200",
            "--n-perm",
            "200",
            "--seed",
            "7",
        ]
    )

    assert rc == 0
    assert out_csv.exists()
    written = pd.read_csv(out_csv)
    c02_row = written[written["band"] == "C02"].iloc[0]
    assert c02_row["n_event"] == 60
    assert abs(c02_row["mean_diff"]) < 2.0