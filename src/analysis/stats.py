"""Lag analysis and autocorrelation-aware inference for exported ABI metrics."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "config.yaml"
DEFAULT_METRICS = PROJECT_ROOT / "data" / "exports" / "all_events_metrics.parquet"
DEFAULT_FLUX = PROJECT_ROOT / "data" / "swpc" / "goes16_swpc_flux.parquet"
DEFAULT_G18_FLUX = PROJECT_ROOT / "data" / "swpc" / "goes18_swpc_flux.parquet"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "exports" / "stats_summary.csv"
DEFAULT_ENHANCED_OUTPUT = PROJECT_ROOT / "data" / "exports" / "enhanced_stats_summary.csv"
DEFAULT_CONTRASTS_OUTPUT = PROJECT_ROOT / "data" / "exports" / "event_contrasts.csv"
PREDICTORS = ("xrsb_flux", "proton_gt10", "proton_gt50", "proton_gt100")
RESPONSE = "outlier_rate_ppm"
ENHANCED_RESPONSES = ("outlier_rate_ppm", "single_pixel_rate_ppm")
CONTRAST_RESPONSES = (
    "outlier_rate_ppm",
    "single_pixel_rate_ppm",
    "multi_pixel_streak_rate_ppm",
)
DEEP_NIGHT_SZA_DEG = 105.0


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
    return pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path)


def _fast_lag_correlations(y: np.ndarray, x: np.ndarray, max_lag: int) -> tuple[np.ndarray, np.ndarray]:
    """Compute lag Pearson correlations and finite pair counts for lags -max_lag..+max_lag."""
    n = y.size
    lags = np.arange(-max_lag, max_lag + 1, dtype=int)
    corrs = np.full(lags.size, np.nan, dtype=float)
    counts = np.zeros(lags.size, dtype=int)
    y_fin = np.isfinite(y)
    x_fin = np.isfinite(x)
    for idx, lag in enumerate(lags):
        if lag > 0:
            ys, xs = y[lag:], x[:-lag]
            valid = y_fin[lag:] & x_fin[:-lag]
        elif lag < 0:
            ys, xs = y[:lag], x[-lag:]
            valid = y_fin[:lag] & x_fin[-lag:]
        else:
            ys, xs = y, x
            valid = y_fin & x_fin
        k = int(valid.sum())
        counts[idx] = k
        if k < 3:
            continue
        lv = ys[valid]
        rv = xs[valid]
        lv_c = lv - lv.mean()
        rv_c = rv - rv.mean()
        denom = np.sqrt(np.dot(lv_c, lv_c) * np.dot(rv_c, rv_c))
        if denom > 0.0:
            corrs[idx] = float(np.dot(lv_c, rv_c) / denom)
    return corrs, counts


def max_lag_permutation_test(
    response: Any,
    predictor: Any,
    *,
    max_lag: int = 18,
    n_permutations: int = 500,
    random_state: int | None = None,
    min_shift: int | None = None,
) -> dict[str, float | int | bool]:
    """Repeat the full [-max_lag, +max_lag] search inside every circular shift.

    By default, excludes circular shifts within a symmetric 2 * max_lag guard
    band around zero (independent of the observed peak) so surrogate shifts do
    not trivially slide an interior lagged peak back into [-max_lag, +max_lag].
    """
    y = np.asarray(response, dtype=float)
    x = np.asarray(predictor, dtype=float)
    if y.ndim != 1 or x.ndim != 1 or y.shape != x.shape:
        raise ValueError("response and predictor must be equal-length 1-D arrays")
    if n_permutations < 1:
        raise ValueError("n_permutations must be positive")
    eff_max_lag = min(max_lag, max(0, y.size - 1))
    lags = np.arange(-eff_max_lag, eff_max_lag + 1, dtype=int)
    obs_corrs, obs_counts = _fast_lag_correlations(y, x, eff_max_lag)
    zero_idx = eff_max_lag
    zero_lag_r = float(obs_corrs[zero_idx])
    zero_lag_n = int(obs_counts[zero_idx])

    finite = np.isfinite(obs_corrs)
    if not finite.any():
        return {
            "peak_lag_scans": 0,
            "peak_correlation": float("nan"),
            "peak_lag_n": 0,
            "hits_search_boundary": False,
            "zero_lag_r": zero_lag_r,
            "zero_lag_n": zero_lag_n,
            "zero_lag_p_value": float("nan"),
            "max_lag_p_value": float("nan"),
            "null_max_abs_r_95": float("nan"),
        }

    best_idx = int(np.flatnonzero(finite)[np.argmax(np.abs(obs_corrs[finite]))])
    peak_lag = int(lags[best_idx])
    peak_r = float(obs_corrs[best_idx])
    peak_n = int(obs_counts[best_idx])
    obs_abs_max = abs(peak_r)

    if min_shift is None:
        if y.size >= 4 * eff_max_lag + 10:
            guard = 2 * eff_max_lag + 1
        elif y.size >= 2 * eff_max_lag + 4:
            guard = eff_max_lag + 1
        else:
            guard = 1
        shifts = np.arange(guard, y.size - guard + 1)
    else:
        if min_shift < 1 or min_shift >= y.size:
            raise ValueError("min_shift must be in [1, n-1]")
        shifts = np.arange(min_shift, y.size)

    rng = np.random.default_rng(random_state)
    drawn_shifts = rng.choice(shifts, size=n_permutations)
    unique_shifts, inverse = np.unique(drawn_shifts, return_inverse=True)

    # Build (n_unique, n) matrix of circularly shifted predictors and evaluate
    # all 37 lags across every unique shift in one vectorized NumPy pass.
    n = y.size
    col_idx = (np.arange(n)[None, :] - unique_shifts[:, None]) % n
    x_shifted = x[col_idx]  # (u, n)
    y_fin = np.isfinite(y)
    x_fin = np.isfinite(x_shifted)

    u = unique_shifts.size
    uniq_corrs = np.full((u, lags.size), np.nan, dtype=float)
    for idx, lag in enumerate(lags):
        if lag > 0:
            ys = y[lag:]
            yf = y_fin[lag:]
            xs = x_shifted[:, :-lag]
            xf = x_fin[:, :-lag]
        elif lag < 0:
            ys = y[:lag]
            yf = y_fin[:lag]
            xs = x_shifted[:, -lag:]
            xf = x_fin[:, -lag:]
        else:
            ys = y
            yf = y_fin
            xs = x_shifted
            xf = x_fin

        valid = yf[None, :] & xf  # (u, m)
        counts = valid.sum(axis=1)
        ok = counts >= 3
        if not np.any(ok):
            continue
        v_ok = valid[ok]
        c_ok = counts[ok].astype(float)
        ys_mat = np.where(v_ok, ys[None, :], 0.0)
        xs_mat = np.where(v_ok, xs[ok], 0.0)
        y_mean = ys_mat.sum(axis=1) / c_ok
        x_mean = xs_mat.sum(axis=1) / c_ok
        yc = np.where(v_ok, ys[None, :] - y_mean[:, None], 0.0)
        xc = np.where(v_ok, xs[ok] - x_mean[:, None], 0.0)
        denom = np.sqrt((yc * yc).sum(axis=1) * (xc * xc).sum(axis=1))
        pos = denom > 0.0
        r_vals = np.full(c_ok.shape, np.nan, dtype=float)
        r_vals[pos] = (yc[pos] * xc[pos]).sum(axis=1) / denom[pos]
        uniq_corrs[ok, idx] = r_vals

    with np.errstate(all="ignore"):
        uniq_has_fin = np.isfinite(uniq_corrs).any(axis=1)
        uniq_max = np.full(u, np.nan, dtype=float)
        if np.any(uniq_has_fin):
            uniq_max[uniq_has_fin] = np.nanmax(np.abs(uniq_corrs[uniq_has_fin]), axis=1)

    null_max = uniq_max[inverse]
    null_zero = uniq_corrs[inverse, zero_idx]

    finite_null_max = null_max[np.isfinite(null_max)]
    if finite_null_max.size:
        max_lag_p = float(
            (1 + np.count_nonzero(finite_null_max >= obs_abs_max))
            / (finite_null_max.size + 1)
        )
        null_95 = float(np.quantile(finite_null_max, 0.95))
    else:
        max_lag_p = float("nan")
        null_95 = float("nan")

    finite_null_zero = null_zero[np.isfinite(null_zero)]
    if np.isfinite(zero_lag_r) and finite_null_zero.size:
        zero_lag_p = float(
            (1 + np.count_nonzero(np.abs(finite_null_zero) >= abs(zero_lag_r)))
            / (finite_null_zero.size + 1)
        )
    else:
        zero_lag_p = float("nan")

    return {
        "peak_lag_scans": peak_lag,
        "peak_correlation": peak_r,
        "peak_lag_n": peak_n,
        "hits_search_boundary": bool(abs(peak_lag) == eff_max_lag and eff_max_lag > 0),
        "zero_lag_r": zero_lag_r,
        "zero_lag_n": zero_lag_n,
        "zero_lag_p_value": zero_lag_p,
        "max_lag_p_value": max_lag_p,
        "null_max_abs_r_95": null_95,
    }


def block_bootstrap_diff_ci(
    treatment: Any,
    control: Any,
    *,
    block_size: int = 6,
    n_resamples: int = 500,
    confidence: float = 0.95,
    random_state: int | None = None,
) -> dict[str, float | bool]:
    """Return moving-block bootstrap difference CI for mean(treatment) - mean(control)."""
    tr = np.asarray(treatment, dtype=float)
    ct = np.asarray(control, dtype=float)
    if tr.ndim != 1 or ct.ndim != 1:
        raise ValueError("treatment and control must be 1-D arrays")
    tr_fin = tr[np.isfinite(tr)]
    ct_fin = ct[np.isfinite(ct)]
    if tr_fin.size == 0 or ct_fin.size == 0:
        return {
            "diff_mean": float("nan"),
            "ci_low": float("nan"),
            "ci_high": float("nan"),
            "ci_excludes_zero": False,
        }
    if block_size < 1 or n_resamples < 1:
        raise ValueError("block_size and n_resamples must be positive")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")

    rng = np.random.default_rng(random_state)
    diffs = np.full(n_resamples, np.nan, dtype=float)

    def _draw_means(series: np.ndarray) -> np.ndarray:
        n = series.size
        b = min(block_size, n)
        n_blocks = int(np.ceil(n / b))
        offsets = np.arange(b)
        means = np.full(n_resamples, np.nan, dtype=float)
        for i in range(n_resamples):
            starts = rng.integers(0, n, size=n_blocks)
            idx = ((starts[:, None] + offsets) % n).ravel()[:n]
            sample = series[idx]
            sample = sample[np.isfinite(sample)]
            if sample.size:
                means[i] = float(np.mean(sample))
        return means

    tr_means = _draw_means(tr)
    ct_means = _draw_means(ct)
    diffs = tr_means - ct_means
    finite = diffs[np.isfinite(diffs)]
    if finite.size == 0:
        return {
            "diff_mean": float(np.mean(tr_fin) - np.mean(ct_fin)),
            "ci_low": float("nan"),
            "ci_high": float("nan"),
            "ci_excludes_zero": False,
        }
    alpha = (1 - confidence) / 2
    low, high = np.quantile(finite, [alpha, 1 - alpha])
    return {
        "diff_mean": float(np.mean(tr_fin) - np.mean(ct_fin)),
        "ci_low": float(low),
        "ci_high": float(high),
        "ci_excludes_zero": bool((low > 0.0) or (high < 0.0)),
    }


def _load_event_windows(
    config_path: Path,
    metrics: pd.DataFrame,
) -> dict[str, tuple[pd.Timestamp, pd.Timestamp]]:
    windows: dict[str, tuple[pd.Timestamp, pd.Timestamp]] = {}
    if config_path.is_file():
        with config_path.open(encoding="utf-8") as stream:
            cfg = yaml.safe_load(stream) or {}
        for name, spec in (cfg.get("events") or {}).items():
            if isinstance(spec, dict) and spec.get("start") and spec.get("end"):
                windows[name] = (
                    pd.Timestamp(spec["start"]).tz_convert("UTC"),
                    pd.Timestamp(spec["end"]).tz_convert("UTC"),
                )
    for event_name, group in metrics.groupby("event"):
        if event_name not in windows:
            start = group["time"].min().floor("10min")
            end = group["time"].max().floor("10min") + pd.Timedelta("10min")
            windows[str(event_name)] = (start, end)
    return windows


def reindex_to_utc_cadence(
    group: pd.DataFrame,
    flux: pd.DataFrame,
    start_utc: pd.Timestamp,
    end_utc: pd.Timestamp,
    *,
    cadence_minutes: int = 10,
    response_columns: tuple[str, ...] = CONTRAST_RESPONSES,
) -> pd.DataFrame:
    """Align a scan group onto an explicit regular UTC cadence grid with NaN gaps."""
    step = pd.Timedelta(minutes=cadence_minutes)
    slots = pd.date_range(start_utc, end_utc - step, freq=step, tz="UTC")
    grid = pd.DataFrame({
        "slot_time": slots.astype("datetime64[ns, UTC]"),
        "midpoint_time": (slots + step / 2).astype("datetime64[ns, UTC]"),
    })
    keep = [col for col in response_columns if col in group.columns]
    if not group.empty:
        mapped = group[["time", *keep]].copy()
        mapped["slot_time"] = mapped["time"].dt.floor(f"{cadence_minutes}min").astype("datetime64[ns, UTC]")
        mapped = mapped.sort_values("time").drop_duplicates(subset=["slot_time"], keep="first")
        grid = grid.merge(mapped[["slot_time", *keep]], on="slot_time", how="left")
    else:
        for col in keep:
            grid[col] = np.nan

    flux_sorted = flux.sort_values("time").copy()
    flux_sorted["time"] = pd.to_datetime(flux_sorted["time"], utc=True).astype("datetime64[ns, UTC]")
    joined = pd.merge_asof(
        grid.sort_values("midpoint_time"),
        flux_sorted,
        left_on="midpoint_time",
        right_on="time",
        direction="nearest",
        tolerance=pd.Timedelta("5min"),
    )
    return joined.sort_values("slot_time").reset_index(drop=True)


def _select_band_gate(group: pd.DataFrame, band_gate: str) -> pd.DataFrame:
    if band_gate == "C13_all":
        return group
    if band_gate == "C02_sza90":
        return group[group["is_nightside"].fillna(False).astype(bool)]
    if band_gate == "C02_deep_sza105":
        if "roi_center_solar_zenith_deg" not in group.columns:
            return group.iloc[0:0]
        sza = pd.to_numeric(group["roi_center_solar_zenith_deg"], errors="coerce")
        return group[sza >= DEEP_NIGHT_SZA_DEG]
    raise ValueError(f"Unknown band_gate: {band_gate!r}")


def _band_gates_for(band: str) -> tuple[str, ...]:
    return ("C02_sza90", "C02_deep_sza105") if str(band).upper() == "C02" else ("C13_all",)


def build_enhanced_stats_summary(
    metrics_path: str | Path = DEFAULT_METRICS,
    flux_path: str | Path = DEFAULT_FLUX,
    *,
    g18_flux_path: str | Path | None = None,
    config_path: str | Path = DEFAULT_CONFIG,
    responses: tuple[str, ...] = ENHANCED_RESPONSES,
    max_lag: int = 18,
    block_size: int = 6,
    n_resamples: int = 500,
    n_permutations: int = 500,
    random_state: int = 42,
) -> pd.DataFrame:
    """Compute gap-aware UTC lag stats, max-lag permutation p-values, and deep-night C02 tracks."""
    metrics = _read_table(Path(metrics_path)).copy()
    g16_flux = _read_table(Path(flux_path)).copy()
    g18_flux = (
        _read_table(Path(g18_flux_path)).copy()
        if g18_flux_path is not None and Path(g18_flux_path).is_file()
        else None
    )
    metrics["time"] = pd.to_datetime(metrics["time"], utc=True).astype("datetime64[ns, UTC]")
    windows = _load_event_windows(Path(config_path), metrics)

    results: list[dict[str, Any]] = []
    for (event, satellite, band), raw_group in metrics.groupby(
        ["event", "satellite", "band"], sort=True
    ):
        start_utc, end_utc = windows[str(event)]
        use_g18_flux = str(satellite).upper() == "G18" and g18_flux is not None
        active_flux = g18_flux if use_g18_flux else g16_flux
        flux_source = "G18" if use_g18_flux else "G16"

        for band_gate in _band_gates_for(str(band)):
            gated = _select_band_gate(raw_group, band_gate)
            grid = reindex_to_utc_cadence(
                gated, active_flux, start_utc, end_utc, response_columns=responses
            )
            n_grid_slots = len(grid)
            for response_col in responses:
                if response_col not in grid.columns:
                    continue
                y = pd.to_numeric(grid[response_col], errors="coerce").to_numpy(float)
                finite_y = y[np.isfinite(y)]
                n_obs = int(finite_y.size)
                n_missing_slots = int(n_grid_slots - n_obs)
                if n_obs:
                    mean_val = float(np.mean(finite_y))
                    ci_low, ci_high = block_bootstrap_ci(
                        y,
                        block_size=min(block_size, n_grid_slots),
                        n_resamples=n_resamples,
                        random_state=random_state,
                    )
                else:
                    mean_val = ci_low = ci_high = float("nan")

                for predictor in PREDICTORS:
                    x = pd.to_numeric(grid[predictor], errors="coerce").to_numpy(float)
                    perm = max_lag_permutation_test(
                        y,
                        x,
                        max_lag=max_lag,
                        n_permutations=n_permutations,
                        random_state=random_state,
                    )
                    results.append({
                        "event": event,
                        "satellite": satellite,
                        "band": band,
                        "band_gate": band_gate,
                        "response_metric": response_col,
                        "flux_source": flux_source,
                        "predictor": predictor,
                        "n_grid_slots": n_grid_slots,
                        "n_observed_scans": n_obs,
                        "n_gap_slots": n_missing_slots,
                        "zero_lag_n": perm["zero_lag_n"],
                        "zero_lag_r": perm["zero_lag_r"],
                        "zero_lag_p_value": perm["zero_lag_p_value"],
                        "peak_lag_scans": perm["peak_lag_scans"],
                        "peak_lag_minutes": int(perm["peak_lag_scans"]) * 10,
                        "peak_lag_n": perm["peak_lag_n"],
                        "peak_correlation": perm["peak_correlation"],
                        "hits_search_boundary": perm["hits_search_boundary"],
                        "max_lag_p_value": perm["max_lag_p_value"],
                        "null_max_abs_r_95": perm["null_max_abs_r_95"],
                        "metric_mean_ppm": mean_val,
                        "metric_mean_ci_low_ppm": ci_low,
                        "metric_mean_ci_high_ppm": ci_high,
                        "block_size_scans": min(block_size, max(1, n_grid_slots)),
                        "n_resamples": n_resamples,
                        "n_permutations": n_permutations,
                        "random_state": random_state,
                    })

    summary = pd.DataFrame(results)
    if not summary.empty:
        summary["zero_lag_fdr_q"] = benjamini_hochberg_qvalues(
            summary["zero_lag_p_value"].to_numpy(float)
        )
        summary["max_lag_fdr_q_global"] = benjamini_hochberg_qvalues(
            summary["max_lag_p_value"].to_numpy(float)
        )
        summary["max_lag_fdr_q_family"] = np.nan
        for _, idx in summary.groupby(["band_gate", "response_metric"]).groups.items():
            pvals = summary.loc[idx, "max_lag_p_value"].to_numpy(float)
            summary.loc[idx, "max_lag_fdr_q_family"] = benjamini_hochberg_qvalues(pvals)
    return summary


def compute_event_contrasts(
    metrics_path: str | Path = DEFAULT_METRICS,
    *,
    config_path: str | Path = DEFAULT_CONFIG,
    responses: tuple[str, ...] = CONTRAST_RESPONSES,
    block_size: int = 6,
    n_resamples: int = 500,
    random_state: int = 42,
) -> pd.DataFrame:
    """Compute moving-block bootstrap 95% CIs for storm-minus-control/baseline differences."""
    metrics = _read_table(Path(metrics_path)).copy()
    metrics["time"] = pd.to_datetime(metrics["time"], utc=True).astype("datetime64[ns, UTC]")
    windows = _load_event_windows(Path(config_path), metrics)
    empty_flux = pd.DataFrame({"time": pd.Series([], dtype="datetime64[ns, UTC]")})

    pairs = [
        ("event_1", "baseline"),
        ("event_2", "baseline"),
        ("event_3", "baseline"),
        ("control_flare", "baseline"),
        ("event_1", "control_flare"),
        ("event_2", "control_flare"),
        ("event_3", "control_flare"),
    ]
    rows: list[dict[str, Any]] = []
    available_events = set(metrics["event"].unique())
    for satellite in sorted(metrics["satellite"].unique()):
        for band in sorted(metrics["band"].unique()):
            for band_gate in _band_gates_for(str(band)):
                grids: dict[str, pd.DataFrame] = {}
                for ev in sorted(available_events):
                    sub = metrics[
                        (metrics["event"] == ev)
                        & (metrics["satellite"] == satellite)
                        & (metrics["band"] == band)
                    ]
                    if sub.empty:
                        continue
                    gated = _select_band_gate(sub, band_gate)
                    start_utc, end_utc = windows[str(ev)]
                    grids[ev] = reindex_to_utc_cadence(
                        gated, empty_flux, start_utc, end_utc, response_columns=responses
                    )

                for treatment_ev, control_ev in pairs:
                    if treatment_ev not in grids or control_ev not in grids:
                        continue
                    for response_col in responses:
                        if response_col not in grids[treatment_ev].columns:
                            continue
                        tr = pd.to_numeric(grids[treatment_ev][response_col], errors="coerce").to_numpy(float)
                        ct = pd.to_numeric(grids[control_ev][response_col], errors="coerce").to_numpy(float)
                        tr_fin = tr[np.isfinite(tr)]
                        ct_fin = ct[np.isfinite(ct)]
                        diff = block_bootstrap_diff_ci(
                            tr,
                            ct,
                            block_size=block_size,
                            n_resamples=n_resamples,
                            random_state=random_state,
                        )
                        rows.append({
                            "treatment_event": treatment_ev,
                            "control_event": control_ev,
                            "satellite": satellite,
                            "band": band,
                            "band_gate": band_gate,
                            "response_metric": response_col,
                            "n_treatment_scans": int(tr_fin.size),
                            "n_control_scans": int(ct_fin.size),
                            "treatment_mean_ppm": float(np.mean(tr_fin)) if tr_fin.size else float("nan"),
                            "control_mean_ppm": float(np.mean(ct_fin)) if ct_fin.size else float("nan"),
                            "diff_mean_ppm": diff["diff_mean"],
                            "diff_ci_low_ppm": diff["ci_low"],
                            "diff_ci_high_ppm": diff["ci_high"],
                            "ci_excludes_zero": diff["ci_excludes_zero"],
                            "block_size_scans": block_size,
                            "n_resamples": n_resamples,
                            "random_state": random_state,
                        })
    return pd.DataFrame(rows)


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
    parser.add_argument("--g18-flux", type=Path, default=None)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--enhanced", action="store_true", help="Also compute gap-aware UTC max-lag and event-contrast exports")
    parser.add_argument("--enhanced-output", type=Path, default=DEFAULT_ENHANCED_OUTPUT)
    parser.add_argument("--contrasts-output", type=Path, default=DEFAULT_CONTRASTS_OUTPUT)
    parser.add_argument("--max-lag", type=int, default=18)
    parser.add_argument("--block-size", type=int, default=6)
    parser.add_argument("--n-resamples", type=int, default=500)
    parser.add_argument("--n-permutations", type=int, default=500)
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args(argv)
    try:
        if args.enhanced:
            enhanced = build_enhanced_stats_summary(
                args.metrics,
                args.flux,
                g18_flux_path=args.g18_flux,
                config_path=args.config,
                max_lag=args.max_lag,
                block_size=args.block_size,
                n_resamples=args.n_resamples,
                n_permutations=args.n_permutations,
                random_state=args.random_state,
            )
            args.enhanced_output.parent.mkdir(parents=True, exist_ok=True)
            enhanced.to_csv(args.enhanced_output, index=False, na_rep="")
            print(f"Wrote {len(enhanced)} enhanced statistical summaries to {args.enhanced_output}")

            contrasts = compute_event_contrasts(
                args.metrics,
                config_path=args.config,
                block_size=args.block_size,
                n_resamples=args.n_resamples,
                random_state=args.random_state,
            )
            args.contrasts_output.parent.mkdir(parents=True, exist_ok=True)
            contrasts.to_csv(args.contrasts_output, index=False, na_rep="")
            print(f"Wrote {len(contrasts)} event contrast summaries to {args.contrasts_output}")
            return 0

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
