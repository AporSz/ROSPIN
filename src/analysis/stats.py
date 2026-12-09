"""Lag analysis and autocorrelation-aware inference for exported ABI metrics."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_METRICS = PROJECT_ROOT / "data" / "exports" / "all_events_metrics.parquet"
DEFAULT_FLUX = PROJECT_ROOT / "data" / "swpc" / "goes16_swpc_flux.parquet"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "exports" / "stats_summary.csv"
PREDICTORS = ("xrsb_flux", "proton_gt10", "proton_gt50", "proton_gt100")
RESPONSE = "outlier_rate_ppm"


def _pearson(left: np.ndarray, right: np.ndarray) -> float:
    if len(left) < 3 or np.std(left) == 0 or np.std(right) == 0:
        return float("nan")
    return float(np.corrcoef(left, right)[0, 1])


def compute_lag_crosscorr(
    response: Any,
    predictor: Any,
    *,
    max_lag: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Return correlation at integer lags; positive lag means predictor leads."""
    y = np.asarray(response, dtype=float)
    x = np.asarray(predictor, dtype=float)
    if y.ndim != 1 or x.ndim != 1 or y.shape != x.shape:
        raise ValueError("response and predictor must be equal-length 1-D arrays")
    if max_lag < 0 or max_lag >= len(y):
        raise ValueError("max_lag must be non-negative and shorter than the signals")
    lags = np.arange(-max_lag, max_lag + 1, dtype=int)
    correlations = np.full(lags.shape, np.nan, dtype=float)
    for index, lag in enumerate(lags):
        if lag > 0:
            left, right = y[lag:], x[:-lag]
        elif lag < 0:
            left, right = y[:lag], x[-lag:]
        else:
            left, right = y, x
        valid = np.isfinite(left) & np.isfinite(right)
        if valid.sum() >= 3:
            correlations[index] = _pearson(left[valid], right[valid])
    return lags, correlations


def block_bootstrap_ci(
    values: Any,
    statistic: Callable[[np.ndarray], float] = np.mean,
    *,
    block_size: int,
    n_resamples: int = 1000,
    confidence: float = 0.95,
    random_state: int | None = None,
) -> tuple[float, float]:
    """Return a circular moving-block percentile CI for a scalar statistic."""
    samples = np.asarray(values, dtype=float)
    if samples.ndim != 1:
        raise ValueError("values must be one-dimensional")
    if not np.isfinite(samples).any():
        raise ValueError("values must contain at least one finite observation")
    if block_size < 1 or n_resamples < 1:
        raise ValueError("block_size and n_resamples must be positive")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    rng = np.random.default_rng(random_state)
    n = samples.size
    blocks_per_sample = int(np.ceil(n / block_size))
    offsets = np.arange(block_size)
    bootstrap_stats = np.empty(n_resamples, dtype=float)
    for index in range(n_resamples):
        starts = rng.integers(0, n, size=blocks_per_sample)
        indices = ((starts[:, None] + offsets) % n).ravel()[:n]
        resample = samples[indices]
        resample = resample[np.isfinite(resample)]
        if resample.size:
            bootstrap_stats[index] = statistic(resample)
        else:
            bootstrap_stats[index] = np.nan
    finite = bootstrap_stats[np.isfinite(bootstrap_stats)]
    if finite.size == 0:
        raise ValueError("statistic returned no finite bootstrap estimates")
    alpha = (1 - confidence) / 2
    low, high = np.quantile(finite, [alpha, 1 - alpha])
    return float(low), float(high)


def circular_shift_permutation_test(
    signal: Any,
    reference: Any,
    *,
    statistic: Callable[[np.ndarray, np.ndarray], float] = _pearson,
    n_permutations: int = 1000,
    random_state: int | None = None,
    min_shift: int = 1,
) -> dict[str, float | int]:
    """Test association against non-zero circular shifts preserving serial order."""
    left = np.asarray(signal, dtype=float)
    right = np.asarray(reference, dtype=float)
    if left.ndim != 1 or right.ndim != 1 or left.shape != right.shape:
        raise ValueError("signal and reference must be equal-length 1-D arrays")
    if n_permutations < 1:
        raise ValueError("n_permutations must be positive")
    valid = np.isfinite(left) & np.isfinite(right)
    if valid.sum() < 3:
        raise ValueError("at least three finite paired observations are required")
    if min_shift < 1 or min_shift >= left.size:
        raise ValueError("min_shift must be in [1, n-1]")
    observed = float(statistic(left[valid], right[valid]))
    if not np.isfinite(observed):
        return {"observed": observed, "p_value": float("nan"), "n": int(valid.sum())}
    rng = np.random.default_rng(random_state)
    shifts = np.arange(min_shift, left.size)
    null = np.empty(n_permutations, dtype=float)
    for index in range(n_permutations):
        shift = int(rng.choice(shifts))
        shifted = np.roll(right, shift)
        shifted_valid = np.isfinite(left) & np.isfinite(shifted)
        null[index] = (
            float(statistic(left[shifted_valid], shifted[shifted_valid]))
            if shifted_valid.sum() >= 3 else np.nan
        )
    null = null[np.isfinite(null)]
    if null.size == 0:
        raise ValueError("circular shifts produced no finite permutation statistics")
    p_value = (1 + np.count_nonzero(np.abs(null) >= abs(observed))) / (null.size + 1)
    return {"observed": observed, "p_value": float(p_value), "n": int(valid.sum())}


def benjamini_hochberg_qvalues(p_values: Any) -> np.ndarray:
    """Return Benjamini-Hochberg adjusted q-values, preserving NaN positions."""
    values = np.asarray(p_values, dtype=float)
    if values.ndim != 1:
        raise ValueError("p_values must be one-dimensional")
    finite_mask = np.isfinite(values)
    finite = values[finite_mask]
    if np.any((finite < 0) | (finite > 1)):
        raise ValueError("finite p_values must be between zero and one")
    q_values = np.full(values.shape, np.nan, dtype=float)
    if finite.size == 0:
        return q_values
    order = np.argsort(finite)
    ranked = finite[order]
    adjusted = ranked * finite.size / np.arange(1, finite.size + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    restored = np.empty(finite.size, dtype=float)
    restored[order] = np.minimum(adjusted, 1.0)
    q_values[finite_mask] = restored
    return q_values


# Compatibility aliases for the original scaffold API.
lag_cross_correlation = compute_lag_crosscorr
block_bootstrap = block_bootstrap_ci
circular_shift_permutation = circular_shift_permutation_test


def _read_table(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"Required analysis input does not exist: {path}")
    return pd.read_parquet(path)


def build_stats_summary(
    metrics_path: str | Path = DEFAULT_METRICS,
    flux_path: str | Path = DEFAULT_FLUX,
    *,
    max_lag: int = 18,
    block_size: int = 6,
    n_resamples: int = 500,
    n_permutations: int = 500,
    random_state: int = 42,
) -> pd.DataFrame:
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
        response = pd.to_numeric(joined[RESPONSE], errors="coerce").to_numpy(float)
        for predictor in PREDICTORS:
            predictor_values = pd.to_numeric(joined[predictor], errors="coerce").to_numpy(float)
            valid_count = int((np.isfinite(response) & np.isfinite(predictor_values)).sum())
            lags, correlations = compute_lag_crosscorr(
                response, predictor_values, max_lag=min(max_lag, max(0, len(response) - 1))
            )
            finite_corr = np.isfinite(correlations)
            if finite_corr.any():
                best_index = np.flatnonzero(finite_corr)[
                    np.argmax(np.abs(correlations[finite_corr]))
                ]
                best_lag = int(lags[best_index])
                best_corr = float(correlations[best_index])
            else:
                best_lag, best_corr = 0, np.nan
            finite_response = response[np.isfinite(response)]
            if finite_response.size:
                ci_low, ci_high = block_bootstrap_ci(
                    finite_response, block_size=min(block_size, finite_response.size),
                    n_resamples=n_resamples, random_state=random_state,
                )
                mean_value = float(np.mean(finite_response))
            else:
                ci_low = ci_high = mean_value = np.nan
            try:
                permutation = circular_shift_permutation_test(
                    response, predictor_values, n_permutations=n_permutations,
                    random_state=random_state,
                )
                p_value = permutation["p_value"]
            except ValueError:
                p_value = np.nan
            results.append({
                "event": event, "satellite": satellite, "band": band,
                "predictor": predictor, "n_pairs": valid_count,
                "peak_lag_scans": best_lag, "peak_lag_minutes": best_lag * 10,
                "peak_correlation": best_corr, "metric_mean_ppm": mean_value,
                "metric_mean_ci_low_ppm": ci_low, "metric_mean_ci_high_ppm": ci_high,
                "circular_shift_p_value": p_value,
                "block_size_scans": min(block_size, max(1, finite_response.size)),
                "n_resamples": n_resamples, "n_permutations": n_permutations,
                "random_state": random_state,
            })
    summary = pd.DataFrame(results)
    summary["fdr_q_value"] = benjamini_hochberg_qvalues(
        summary["circular_shift_p_value"].to_numpy(float)
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run lag and autocorrelation-aware GOES statistics.")
    parser.add_argument("--metrics", type=Path, default=DEFAULT_METRICS)
    parser.add_argument("--flux", type=Path, default=DEFAULT_FLUX)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-lag", type=int, default=18)
    parser.add_argument("--block-size", type=int, default=6)
    parser.add_argument("--n-resamples", type=int, default=500)
    parser.add_argument("--n-permutations", type=int, default=500)
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args(argv)
    try:
        summary = build_stats_summary(
            args.metrics, args.flux, max_lag=args.max_lag,
            block_size=args.block_size, n_resamples=args.n_resamples,
            n_permutations=args.n_permutations, random_state=args.random_state,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        summary.to_csv(args.output, index=False, na_rep="")
        print(f"Wrote {len(summary)} statistical summaries to {args.output}")
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
