"""Offline tests for gap-aware lag analysis and selected-peak permutation tests."""

import numpy as np
import pandas as pd
import pytest

from src.analysis.gap_aware_stats import (
    build_gap_aware_stats_summary,
    compute_lag_crosscorr,
    compute_lag_crosscorr_timegrid,
    peak_lag_permutation_test,
    resample_to_time_grid,
)
from src.analysis.stats import PREDICTORS


def test_resample_inserts_nan_for_missing_cadences():
    # 10-minute cadence with the 01:00 slot absent.
    time = pd.to_datetime(
        ["2024-05-10T00:40Z", "2024-05-10T00:50Z", "2024-05-10T01:10Z"]
    )
    grid, values = resample_to_time_grid(time, [1.0, 2.0, 3.0], cadence_minutes=10)

    assert len(grid) == 4  # 00:40, 00:50, 01:00, 01:10
    assert np.array_equal(np.isfinite(values), [True, True, False, True])
    assert values[0] == 1.0 and values[-1] == 3.0


def test_timegrid_lag_is_literal_minutes_across_a_filtered_block():
    """A large filtered block (the event_2 C02 nightside case) corrupts index lags.

    When a consecutive block of cadences is removed, the index-based view glues the
    pre-gap and post-gap samples together, so a fixed elapsed-time lag no longer
    corresponds to a fixed index shift. The grid-aware correlation reinserts NaN for
    the block and recovers the true 30-minute lag.
    """
    rng = np.random.default_rng(3)
    n = 60
    # Non-wrapped lagged pair: response(t) = predictor(t - 3 steps) = 30 minutes.
    drive = np.cumsum(rng.normal(size=n + 3))
    time_full = pd.date_range("2024-05-10T00:00Z", periods=n, freq="10min")
    predictor_full = drive[3:]
    response_full = drive[:n]

    # Drop a consecutive 20-sample nightside-style block (indices 20..39).
    keep = np.ones(n, dtype=bool)
    keep[20:40] = False
    time = time_full[keep]
    response = response_full[keep]
    predictor = predictor_full[keep]

    lag_minutes, correlations = compute_lag_crosscorr_timegrid(
        response, predictor, time, max_lag=8, cadence_minutes=10
    )
    best_lag = lag_minutes[np.nanargmax(correlations)]
    assert best_lag == 30.0  # literal elapsed-time lag, gap bridged with NaN

    # The grid spans the full UTC extent (40 slots incl. the NaN block), whereas the
    # index-based series only has 40 observed rows collapsed together. A one-step
    # index shift therefore represents a variable, non-10-minute jump across the gap,
    # so index "minutes" (steps x 10) cannot be read as elapsed time.
    grid, _ = resample_to_time_grid(time, response, cadence_minutes=10)
    assert len(grid) == 60  # full UTC span restored
    assert len(response) == 40  # observed rows after the block drop
    span_minutes = (grid[-1] - grid[0]).total_seconds() / 60
    assert span_minutes == 590  # 59 cadence steps x 10 min, gap included


def test_peak_lag_permutation_detects_signal_and_spares_noise():
    # A non-periodic random walk makes the shift-null well separated from a genuine
    # lagged relationship (a pure sinusoid would correlate with its own shifts).
    rng = np.random.default_rng(5)
    n = 120
    time = pd.date_range("2024-05-10T00:00Z", periods=n, freq="10min")
    # Non-wrapped lagged pair so circular shifts genuinely break the relationship.
    drive = np.cumsum(rng.normal(size=n + 4))
    predictor = drive[4:]
    response = drive[:n]

    signal = peak_lag_permutation_test(
        response, predictor, time, max_lag=10, n_permutations=500, random_state=7
    )
    assert signal["observed_peak_r"] > 0.9
    assert signal["peak_lag_p_value"] <= 0.1

    noise = rng.normal(size=n)
    null = peak_lag_permutation_test(
        response, noise, time, max_lag=10, n_permutations=500, random_state=7
    )
    assert null["peak_lag_p_value"] > 0.2


def test_peak_lag_permutation_is_seeded():
    time = pd.date_range("2024-05-10T00:00Z", periods=60, freq="10min")
    base = np.sin(np.arange(60) / 4.0)
    response = np.roll(base, 2)
    first = peak_lag_permutation_test(
        response, base, time, max_lag=6, n_permutations=100, random_state=17
    )
    second = peak_lag_permutation_test(
        response, base, time, max_lag=6, n_permutations=100, random_state=17
    )
    assert first == second


def _synthetic_exports(tmp_path):
    """Two groups on a regular grid: one C13 (no gap) and one C02 (nightside gap)."""
    rng = np.random.default_rng(0)
    times = pd.date_range("2024-05-10T00:00Z", periods=48, freq="10min")
    frames = []
    for band in ("C13", "C02"):
        rate = rng.normal(1000.0, 50.0, size=len(times))
        is_night = np.ones(len(times), dtype=bool)
        if band == "C02":
            # Keep only the first and last thirds nightside -> an interior jump.
            is_night[16:32] = False
        frames.append(pd.DataFrame({
            "event": "event_x", "time": times, "satellite": "G16", "band": band,
            "is_nightside": is_night, "outlier_rate_ppm": rate,
        }))
    metrics = pd.concat(frames, ignore_index=True)
    metrics_path = tmp_path / "metrics.parquet"
    metrics.to_parquet(metrics_path, index=False)

    flux = pd.DataFrame({"time": times})
    for predictor in PREDICTORS:
        flux[predictor] = rng.normal(size=len(times))
    flux_path = tmp_path / "flux.parquet"
    flux.to_parquet(flux_path, index=False)
    return metrics_path, flux_path


def test_build_gap_aware_summary_writes_expected_schema(tmp_path):
    metrics_path, flux_path = _synthetic_exports(tmp_path)
    summary = build_gap_aware_stats_summary(
        metrics_path, flux_path, max_lag=6,
        n_resamples=50, n_permutations=50, random_state=42,
    )
    # 2 bands x 4 predictors.
    assert len(summary) == 2 * len(PREDICTORS)
    assert {"peak_lag_minutes", "peak_lag_p_value", "fdr_q_value",
            "peak_lag_at_boundary", "grid_cadence_minutes"} <= set(summary.columns)
    assert summary["peak_lag_p_value"].between(0, 1).all()
    assert summary["fdr_q_value"].dropna().between(0, 1).all()
    # Peak lags are multiples of the grid cadence.
    assert (summary["peak_lag_minutes"] % 10 == 0).all()
