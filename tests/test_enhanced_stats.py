"""Unit tests for gap-aware UTC lag analysis, max-lag permutations, and event contrasts."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.analysis.stats import (
    _fast_lag_correlations,
    block_bootstrap_diff_ci,
    build_enhanced_stats_summary,
    compute_event_contrasts,
    compute_lag_crosscorr,
    max_lag_permutation_test,
    reindex_to_utc_cadence,
)


def test_fast_lag_correlations_matches_compute_lag_crosscorr_exactly():
    rng = np.random.default_rng(12)
    x = rng.normal(size=100)
    y = np.roll(x, 3) + rng.normal(scale=0.2, size=100)
    y[[5, 22, 60]] = np.nan
    x[[10, 61]] = np.nan

    lags, ref = compute_lag_crosscorr(y, x, max_lag=10)
    fast, counts = _fast_lag_correlations(y, x, max_lag=10)

    assert len(lags) == len(fast) == len(counts) == 21
    assert np.allclose(fast, ref, equal_nan=True, atol=1e-12)
    assert counts[10] == int((np.isfinite(y) & np.isfinite(x)).sum())


def test_reindex_to_utc_cadence_preserves_missing_gaps_as_nans():
    start = pd.Timestamp("2024-06-08T00:00:00Z")
    end = pd.Timestamp("2024-06-08T01:00:00Z")
    # Drop the 00:20Z and 00:40Z scans to simulate NOAA archive gaps
    times = pd.to_datetime([
        "2024-06-08T00:05:00Z",
        "2024-06-08T00:15:00Z",
        "2024-06-08T00:35:00Z",
        "2024-06-08T00:55:00Z",
    ])
    group = pd.DataFrame({
        "time": times,
        "outlier_rate_ppm": [10.0, 20.0, 40.0, 60.0],
        "single_pixel_rate_ppm": [1.0, 2.0, 4.0, 6.0],
    })
    flux = pd.DataFrame({
        "time": pd.date_range(start, end, freq="1min", tz="UTC"),
        "xrsb_flux": 1e-5,
        "proton_gt10": np.arange(61, dtype=float),
        "proton_gt50": 1.0,
        "proton_gt100": 0.5,
    })

    grid = reindex_to_utc_cadence(
        group, flux, start, end, response_columns=("outlier_rate_ppm", "single_pixel_rate_ppm")
    )
    assert len(grid) == 6
    assert grid["outlier_rate_ppm"].isna().tolist() == [False, False, True, False, True, False]
    assert grid["proton_gt10"].notna().all()


def test_max_lag_permutation_recovers_true_lagged_signal_and_rejects_noise():
    rng = np.random.default_rng(7)
    t = np.arange(144)
    predictor = np.exp(-0.5 * ((t - 50) / 8.0) ** 2) + rng.normal(scale=0.03, size=144)
    response = np.roll(predictor, 5) + rng.normal(scale=0.05, size=144)

    strong = max_lag_permutation_test(
        response, predictor, max_lag=12, n_permutations=100, random_state=42
    )
    assert strong["peak_lag_scans"] == 5
    assert strong["peak_correlation"] > 0.9
    assert strong["hits_search_boundary"] is False
    assert strong["max_lag_p_value"] <= 0.05

    unrelated = rng.normal(size=144)
    null_res = max_lag_permutation_test(
        unrelated, predictor, max_lag=12, n_permutations=100, random_state=42
    )
    assert null_res["max_lag_p_value"] > 0.05


def test_block_bootstrap_diff_ci_separates_elevated_event_from_baseline():
    rng = np.random.default_rng(99)
    control = rng.normal(10.0, 1.0, size=144)
    treatment = rng.normal(25.0, 1.0, size=144)

    res = block_bootstrap_diff_ci(
        treatment, control, block_size=6, n_resamples=200, random_state=42
    )
    assert 13.0 < res["diff_mean"] < 17.0
    assert res["ci_low"] > 0.0
    assert res["ci_excludes_zero"] is True


def test_build_enhanced_stats_and_contrasts_deep_night_and_g18_flux(tmp_path):
    start = pd.Timestamp("2024-05-11T00:00:00Z")
    times = pd.date_range(start + pd.Timedelta("5min"), periods=24, freq="10min", tz="UTC")
    rows = []
    for ev, offset in (("baseline", 0.0), ("control_flare", 1.0), ("event_1", 15.0)):
        for sat in ("G16", "G18"):
            for idx, ts in enumerate(times):
                # First 12 scans are twilight (SZA=95), last 12 are deep night (SZA=140)
                sza = 95.0 if idx < 12 else 140.0
                val = (1000.0 if idx < 12 else offset + (idx % 3) * 0.2)
                rows.append({
                    "event": ev,
                    "time": ts,
                    "satellite": sat,
                    "band": "C02",
                    "is_nightside": True,
                    "roi_center_solar_zenith_deg": sza,
                    "outlier_rate_ppm": val,
                    "single_pixel_rate_ppm": val * 0.5,
                    "multi_pixel_streak_rate_ppm": val * 0.1,
                })
    metrics_csv = tmp_path / "metrics.csv"
    pd.DataFrame(rows).to_csv(metrics_csv, index=False)

    flux_times = pd.date_range(start, periods=240, freq="1min", tz="UTC")
    flux16 = pd.DataFrame({
        "time": flux_times,
        "xrsb_flux": np.linspace(1e-6, 1e-4, 240),
        "proton_gt10": np.linspace(1.0, 100.0, 240),
        "proton_gt50": np.linspace(0.5, 20.0, 240),
        "proton_gt100": np.linspace(0.2, 5.0, 240),
    })
    flux18 = flux16.copy()
    flux18["proton_gt10"] *= 0.85
    p16 = tmp_path / "g16.parquet"
    p18 = tmp_path / "g18.parquet"
    flux16.to_parquet(p16, index=False)
    flux18.to_parquet(p18, index=False)

    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "events:\n"
        "  baseline: {start: '2024-05-11T00:00:00Z', end: '2024-05-11T04:00:00Z'}\n"
        "  control_flare: {start: '2024-05-11T00:00:00Z', end: '2024-05-11T04:00:00Z'}\n"
        "  event_1: {start: '2024-05-11T00:00:00Z', end: '2024-05-11T04:00:00Z'}\n",
        encoding="utf-8",
    )

    enhanced = build_enhanced_stats_summary(
        metrics_csv,
        p16,
        g18_flux_path=p18,
        config_path=cfg_path,
        max_lag=4,
        block_size=3,
        n_resamples=30,
        n_permutations=30,
        random_state=42,
    )
    assert set(enhanced["band_gate"]) == {"C02_sza90", "C02_deep_sza105"}
    assert set(enhanced["response_metric"]) == {"outlier_rate_ppm", "single_pixel_rate_ppm"}
    assert set(enhanced.loc[enhanced["satellite"] == "G16", "flux_source"]) == {"G16"}
    assert set(enhanced.loc[enhanced["satellite"] == "G18", "flux_source"]) == {"G18"}
    deep_g16 = enhanced[
        (enhanced["event"] == "event_1")
        & (enhanced["satellite"] == "G16")
        & (enhanced["band_gate"] == "C02_deep_sza105")
        & (enhanced["response_metric"] == "outlier_rate_ppm")
    ].iloc[0]
    assert deep_g16["n_observed_scans"] == 12
    assert deep_g16["n_gap_slots"] == 12
    assert deep_g16["metric_mean_ppm"] < 20.0  # Twilight 1000 ppm frames excluded!

    contrasts = compute_event_contrasts(
        metrics_csv,
        config_path=cfg_path,
        block_size=3,
        n_resamples=50,
        random_state=42,
    )
    c_row = contrasts[
        (contrasts["treatment_event"] == "event_1")
        & (contrasts["control_event"] == "control_flare")
        & (contrasts["satellite"] == "G16")
        & (contrasts["band_gate"] == "C02_deep_sza105")
        & (contrasts["response_metric"] == "outlier_rate_ppm")
    ].iloc[0]
    assert c_row["diff_mean_ppm"] == pytest.approx(14.0, abs=0.5)
    assert bool(c_row["ci_excludes_zero"]) is True
