"""Gap-aware lag analysis and selected-peak permutation tests.

This module is an additive, experimental complement to ``src/analysis/stats.py``.
It addresses two limitations of the published baseline summary:

1. **Gap-aware lags.** ``stats.py`` lags by array index, so one row-shift silently
   crosses the 730-minute nightside jump in ``event_2`` C02 (created by the
   ``is_nightside`` filter, not a data gap) and the 20-minute hole in
   ``event_3`` G16 C13. Here each group is reindexed onto a regular UTC grid
   (missing/filtered cadences become NaN) before lagging, so ``lag * cadence`` is
   always literal elapsed time.

2. **Selected-peak permutation test.** The baseline circular-shift test only tests
   the zero-lag correlation, while Table 2 reports a *selected* peak lag chosen as
   the max absolute correlation over the search. ``peak_lag_permutation_test``
   repeats the full lag search inside every circular shift, giving a valid p-value
   for the selected peak.

The baseline exports are never overwritten: results are written to
``data/exports/experimental/stats_summary_gapaware.csv`` by default.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.analysis.stats import (
    PREDICTORS,
    RESPONSE,
    _pearson,
    _read_table,
    benjamini_hochberg_qvalues,
    block_bootstrap_ci,
    compute_lag_crosscorr,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_METRICS = PROJECT_ROOT / "data" / "exports" / "all_events_metrics.parquet"
DEFAULT_FLUX = PROJECT_ROOT / "data" / "swpc" / "goes16_swpc_flux.parquet"
DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data" / "exports" / "experimental" / "stats_summary_gapaware.csv"
)
CADENCE_MINUTES = 10


def resample_to_time_grid(
    time: Any,
    values: Any,
    *,
    cadence_minutes: int = CADENCE_MINUTES,
) -> tuple[pd.DatetimeIndex, np.ndarray]:
    """Place ``values`` on a regular UTC grid, filling absent cadences with NaN.

    Observations are snapped to the nearest grid slot. The grid spans the first to
    the last observed timestamp at ``cadence_minutes`` spacing, so a one-step lag on
    the returned array corresponds to exactly ``cadence_minutes`` of elapsed time.
    """
    times = pd.to_datetime(pd.Series(time), utc=True)
    data = pd.to_numeric(pd.Series(np.asarray(values)), errors="coerce").to_numpy(float)
    if len(times) != len(data):
        raise ValueError("time and values must be equal length")
    finite = times.notna().to_numpy()
    if not finite.any():
        raise ValueError("time must contain at least one valid timestamp")
    times = times[finite]
    data = data[finite]
    order = np.argsort(times.to_numpy())
    times = times.iloc[order].reset_index(drop=True)
    data = data[order]

    step = pd.Timedelta(minutes=cadence_minutes)
    grid = pd.date_range(times.iloc[0], times.iloc[-1], freq=step)
    if len(grid) == 0:
        grid = pd.DatetimeIndex([times.iloc[0]])
    gridded = np.full(len(grid), np.nan, dtype=float)
    # Snap each observation to its nearest grid slot; last write wins on collision.
    offsets = (times - grid[0]) / step
    slots = np.rint(offsets.to_numpy(dtype=float)).astype(int)
    slots = np.clip(slots, 0, len(grid) - 1)
    for slot, value in zip(slots, data):
        gridded[slot] = value
    return grid, gridded


def compute_lag_crosscorr_timegrid(
    response: Any,
    predictor: Any,
    time: Any,
    *,
    max_lag: int,
    cadence_minutes: int = CADENCE_MINUTES,
) -> tuple[np.ndarray, np.ndarray]:
    """Lag cross-correlation on a regular UTC grid.

    Returns ``(lag_minutes, correlations)`` where positive lag means the predictor
    leads. Grid slots without an observation hold NaN and are dropped pairwise by
    :func:`compute_lag_crosscorr`, so every reported lag is literal elapsed time.
    """
    grid_r, response_grid = resample_to_time_grid(
        time, response, cadence_minutes=cadence_minutes
    )
    grid_p, predictor_grid = resample_to_time_grid(
        time, predictor, cadence_minutes=cadence_minutes
    )
    if len(grid_r) != len(grid_p) or not grid_r.equals(grid_p):
        raise ValueError("response and predictor must share a time vector")
    effective_max = min(max_lag, max(0, len(response_grid) - 1))
    lag_steps, correlations = compute_lag_crosscorr(
        response_grid, predictor_grid, max_lag=effective_max
    )
    return lag_steps * cadence_minutes, correlations


def _select_peak(lag_values: np.ndarray, correlations: np.ndarray) -> tuple[float, float]:
    finite = np.isfinite(correlations)
    if not finite.any():
        return 0.0, float("nan")
    best = np.flatnonzero(finite)[np.argmax(np.abs(correlations[finite]))]
    return float(lag_values[best]), float(correlations[best])


def peak_lag_permutation_test(
    response: Any,
    predictor: Any,
    time: Any,
    *,
    max_lag: int,
    cadence_minutes: int = CADENCE_MINUTES,
    n_permutations: int = 500,
    random_state: int | None = None,
    min_shift: int = 1,
) -> dict[str, float | int]:
    """Test the *selected* peak lag against circular shifts that repeat the search.

    For each circular shift of the gridded predictor, the full lag search is redone
    and the max absolute correlation is kept as the null statistic. The returned
    p-value compares the observed selected peak magnitude against that null, so it
    tests the quantity actually reported (the selected peak), not zero lag.
    """
    grid, response_grid = resample_to_time_grid(
        time, response, cadence_minutes=cadence_minutes
    )
    _, predictor_grid = resample_to_time_grid(
        time, predictor, cadence_minutes=cadence_minutes
    )
    n = len(response_grid)
    if n_permutations < 1:
        raise ValueError("n_permutations must be positive")
    if min_shift < 1 or min_shift >= n:
        raise ValueError("min_shift must be in [1, n-1]")
    effective_max = min(max_lag, max(0, n - 1))

    def search_statistic(predictor_values: np.ndarray) -> float:
        lag_steps, correlations = compute_lag_crosscorr(
            response_grid, predictor_values, max_lag=effective_max
        )
        _, peak = _select_peak(lag_steps, correlations)
        return peak

    observed = search_statistic(predictor_grid)
    valid = int((np.isfinite(response_grid) & np.isfinite(predictor_grid)).sum())
    if not np.isfinite(observed):
        return {
            "observed_peak_r": observed,
            "peak_lag_p_value": float("nan"),
            "n": valid,
        }
    rng = np.random.default_rng(random_state)
    shifts = np.arange(min_shift, n)
    null = np.empty(n_permutations, dtype=float)
    for index in range(n_permutations):
        shift = int(rng.choice(shifts))
        null[index] = search_statistic(np.roll(predictor_grid, shift))
    null = null[np.isfinite(null)]
    if null.size == 0:
        return {
            "observed_peak_r": observed,
            "peak_lag_p_value": float("nan"),
            "n": valid,
        }
    p_value = (1 + np.count_nonzero(np.abs(null) >= abs(observed))) / (null.size + 1)
    return {
        "observed_peak_r": observed,
        "peak_lag_p_value": float(p_value),
        "n": valid,
    }


def build_gap_aware_stats_summary(
    metrics_path: str | Path = DEFAULT_METRICS,
    flux_path: str | Path = DEFAULT_FLUX,
    *,
    max_lag: int = 18,
    cadence_minutes: int = CADENCE_MINUTES,
    block_size: int = 6,
    n_resamples: int = 500,
    n_permutations: int = 500,
    random_state: int = 42,
) -> pd.DataFrame:
    """Gap-aware companion to ``stats.build_stats_summary`` (experimental output)."""
    metrics = _read_table(Path(metrics_path))
    flux = _read_table(Path(flux_path))
    required_metrics = {"event", "time", "satellite", "band", "is_nightside", RESPONSE}
    required_flux = {"time", *PREDICTORS}
    if missing := required_metrics - set(metrics.columns):
        raise ValueError(f"Metrics export missing columns: {', '.join(sorted(missing))}")
    if missing := required_flux - set(flux.columns):
        raise ValueError(f"SWPC export missing columns: {', '.join(sorted(missing))}")
    metrics = metrics.copy()
    flux = flux.copy()
    metrics["time"] = pd.to_datetime(metrics["time"], utc=True).astype("datetime64[ns, UTC]")
    flux["time"] = pd.to_datetime(flux["time"], utc=True).astype("datetime64[ns, UTC]")
    flux = flux.sort_values("time")
    results: list[dict[str, Any]] = []

    for (event, satellite, band), group in metrics.groupby(
        ["event", "satellite", "band"], sort=True
    ):
        group = group.sort_values("time").copy()
        if str(band).upper() == "C02":
            group = group[group["is_nightside"].fillna(False).astype(bool)]
        joined = pd.merge_asof(
            group.sort_values("time"),
            flux,
            on="time",
            direction="nearest",
            tolerance=pd.Timedelta("5min"),
        )
        time_values = joined["time"]
        response = pd.to_numeric(joined[RESPONSE], errors="coerce").to_numpy(float)
        for predictor in PREDICTORS:
            predictor_values = pd.to_numeric(
                joined[predictor], errors="coerce"
            ).to_numpy(float)
            valid_count = int(
                (np.isfinite(response) & np.isfinite(predictor_values)).sum()
            )
            lag_minutes, correlations = compute_lag_crosscorr_timegrid(
                response, predictor_values, time_values,
                max_lag=max_lag, cadence_minutes=cadence_minutes,
            )
            best_lag_minutes, best_corr = _select_peak(lag_minutes, correlations)
            lag_boundary = (
                bool(abs(best_lag_minutes) >= max_lag * cadence_minutes)
                if np.isfinite(best_corr) else False
            )
            finite_response = response[np.isfinite(response)]
            if finite_response.size:
                ci_low, ci_high = block_bootstrap_ci(
                    finite_response,
                    block_size=min(block_size, finite_response.size),
                    n_resamples=n_resamples, random_state=random_state,
                )
                mean_value = float(np.mean(finite_response))
            else:
                ci_low = ci_high = mean_value = np.nan
            peak_test = peak_lag_permutation_test(
                response, predictor_values, time_values,
                max_lag=max_lag, cadence_minutes=cadence_minutes,
                n_permutations=n_permutations, random_state=random_state,
            )
            results.append({
                "event": event, "satellite": satellite, "band": band,
                "predictor": predictor, "n_pairs": valid_count,
                "peak_lag_minutes": best_lag_minutes,
                "peak_correlation": best_corr,
                "peak_lag_at_boundary": lag_boundary,
                "metric_mean_ppm": mean_value,
                "metric_mean_ci_low_ppm": ci_low,
                "metric_mean_ci_high_ppm": ci_high,
                "peak_lag_p_value": peak_test["peak_lag_p_value"],
                "grid_cadence_minutes": cadence_minutes,
                "max_lag_minutes": max_lag * cadence_minutes,
                "block_size_scans": min(block_size, max(1, finite_response.size)),
                "n_resamples": n_resamples, "n_permutations": n_permutations,
                "random_state": random_state,
            })
    summary = pd.DataFrame(results)
    summary["fdr_q_value"] = benjamini_hochberg_qvalues(
        summary["peak_lag_p_value"].to_numpy(float)
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run gap-aware lag statistics with selected-peak permutation tests."
    )
    parser.add_argument("--metrics", type=Path, default=DEFAULT_METRICS)
    parser.add_argument("--flux", type=Path, default=DEFAULT_FLUX)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-lag", type=int, default=18)
    parser.add_argument("--cadence-minutes", type=int, default=CADENCE_MINUTES)
    parser.add_argument("--block-size", type=int, default=6)
    parser.add_argument("--n-resamples", type=int, default=500)
    parser.add_argument("--n-permutations", type=int, default=500)
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args(argv)
    try:
        summary = build_gap_aware_stats_summary(
            args.metrics, args.flux, max_lag=args.max_lag,
            cadence_minutes=args.cadence_minutes, block_size=args.block_size,
            n_resamples=args.n_resamples, n_permutations=args.n_permutations,
            random_state=args.random_state,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        summary.to_csv(args.output, index=False, na_rep="")
        print(f"Wrote {len(summary)} gap-aware statistical summaries to {args.output}")
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
