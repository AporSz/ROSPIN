"""Formal event-vs-control block-bootstrap and permutation comparisons."""

from __future__ import annotations

import argparse
import inspect
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.analysis.stats import benjamini_hochberg_qvalues, block_bootstrap_ci

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXPORTS_DIR = PROJECT_ROOT / "data" / "exports"
DEFAULT_OUTPUT_PATH = DEFAULT_EXPORTS_DIR / "experimental" / "event_vs_control.csv"

STORM_EVENTS: tuple[str, ...] = ("event_1", "event_2", "event_3")
CONTROL_EVENTS: tuple[str, ...] = ("baseline", "control_flare")
BLOCK_LEN_SCANS = 6  # 6 scans x 10 min = 60 min autocorrelation block


def _call_block_bootstrap_ci(
    *arrays: np.ndarray,
    block_len: int = BLOCK_LEN_SCANS,
    n_boot: int = 2000,
    seed: int = 42,
) -> tuple[float, float]:
    """Adapt to block_bootstrap_ci's exact parameter names in src.analysis.stats."""
    sig = inspect.signature(block_bootstrap_ci)
    params = sig.parameters
    kwargs: dict[str, Any] = {}

    for name in ("block_len", "block_size", "block_length"):
        if name in params:
            kwargs[name] = block_len
            break

    for name in ("n_boot", "n_bootstrap", "n_resamples", "num_boot"):
        if name in params:
            kwargs[name] = n_boot
            break

    if "rng" in params:
        kwargs["rng"] = np.random.default_rng(seed)
    elif "seed" in params:
        kwargs["seed"] = seed
    elif "random_state" in params:
        kwargs["random_state"] = seed

    result = block_bootstrap_ci(*arrays, **kwargs)

    if isinstance(result, dict):
        low = result.get("ci_low", result.get("low", result.get("lower")))
        high = result.get("ci_high", result.get("high", result.get("upper")))
        return float(low), float(high)

    seq = tuple(result)
    if len(seq) == 2:
        return float(seq[0]), float(seq[1])
    if len(seq) >= 3:
        # Handle (mean, ci_low, ci_high) return convention
        return float(seq[-2]), float(seq[-1])
    raise ValueError(f"Unexpected return structure from block_bootstrap_ci: {result!r}")


def _two_sample_block_bootstrap_ci(
    event_vals: np.ndarray,
    control_vals: np.ndarray,
    block_len: int = BLOCK_LEN_SCANS,
    n_boot: int = 2000,
    seed: int = 42,
) -> tuple[float, float]:
    """Compute block-bootstrap 95% CI for mean(event_vals) - mean(control_vals)."""
    params = list(inspect.signature(block_bootstrap_ci).parameters.values())
    positional_data_params = [
        p
        for p in params
        if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
        and p.default is p.empty
    ]

    if len(positional_data_params) >= 2:
        return _call_block_bootstrap_ci(
            event_vals,
            control_vals,
            block_len=block_len,
            n_boot=n_boot,
            seed=seed,
        )

    # Fallback when block_bootstrap_ci is 1-sample: combine group CIs in quadrature
    mean_e = float(np.mean(event_vals))
    mean_c = float(np.mean(control_vals))
    diff = mean_e - mean_c

    low_e, high_e = _call_block_bootstrap_ci(
        event_vals, block_len=block_len, n_boot=n_boot, seed=seed
    )
    low_c, high_c = _call_block_bootstrap_ci(
        control_vals, block_len=block_len, n_boot=n_boot, seed=seed + 1
    )

    half_width_e = 0.5 * (high_e - low_e)
    half_width_c = 0.5 * (high_c - low_c)
    combined_half_width = float(np.hypot(half_width_e, half_width_c))
    return diff - combined_half_width, diff + combined_half_width


def circular_block_permutation_pvalue(
    event_vals: np.ndarray,
    control_vals: np.ndarray,
    block_len: int = BLOCK_LEN_SCANS,
    n_perm: int = 2000,
    rng: np.random.Generator | None = None,
) -> float:
    """Two-sided circular moving-block permutation p-value for difference in means."""
    if rng is None:
        rng = np.random.default_rng(42)

    x = np.asarray(event_vals, dtype=float)
    y = np.asarray(control_vals, dtype=float)
    n_e = x.size
    n_c = y.size
    if n_e == 0 or n_c == 0:
        return float("nan")

    obs_diff = float(np.mean(x) - np.mean(y))
    pooled = np.concatenate([x, y])
    total_n = pooled.size
    eff_block = max(1, min(block_len, total_n))
    n_blocks = int(np.ceil(total_n / eff_block))
    offsets = np.arange(eff_block)[None, :]

    exceed_count = 0
    batch_size = 500
    for start_idx in range(0, n_perm, batch_size):
        cur_batch = min(batch_size, n_perm - start_idx)
        starts = rng.integers(0, total_n, size=(cur_batch, n_blocks))
        idx = (starts[:, :, None] + offsets[None, :, :]) % total_n
        perm_samples = pooled[idx.reshape(cur_batch, -1)[:, :total_n]]

        perm_event_means = np.mean(perm_samples[:, :n_e], axis=1)
        perm_ctrl_means = np.mean(perm_samples[:, n_e:], axis=1)
        perm_diffs = perm_event_means - perm_ctrl_means
        exceed_count += int(np.sum(np.abs(perm_diffs) >= abs(obs_diff)))

    return float((1 + exceed_count) / (n_perm + 1))


def load_scan_metrics(exports_dir: Path = DEFAULT_EXPORTS_DIR) -> pd.DataFrame:
    """Load cached scan-level metrics from data/exports (read-only, no network I/O)."""
    canonical_parquet = exports_dir / "all_events_metrics.parquet"
    canonical_csv = exports_dir / "all_events_metrics.csv"

    if canonical_parquet.exists():
        combined = pd.read_parquet(canonical_parquet)
    elif canonical_csv.exists():
        combined = pd.read_csv(canonical_csv)
    else:
        parquet_files = sorted(
            p for p in exports_dir.glob("*.parquet") if "swpc" not in p.name.lower()
        )
        if not parquet_files:
            raise FileNotFoundError(f"No scan metrics files found in {exports_dir}")

        frames: list[pd.DataFrame] = []
        for path in parquet_files:
            df = pd.read_parquet(path)
            if "event" not in df.columns:
                stem = path.stem
                for known in (*STORM_EVENTS, *CONTROL_EVENTS):
                    if stem.startswith(known):
                        df = df.copy()
                        df["event"] = known
                        break
            frames.append(df)
        combined = pd.concat(frames, ignore_index=True)

    if "time" in combined.columns:
        combined["time"] = pd.to_datetime(combined["time"], utc=True)
        sort_cols = [c for c in ("satellite", "band", "event", "time") if c in combined.columns]
        combined = combined.sort_values(sort_cols).reset_index(drop=True)
    return combined


def _filter_group_series(
    df: pd.DataFrame,
    satellite: str,
    band: str,
    event: str,
    metric_col: str = "outlier_rate_ppm",
) -> np.ndarray:
    """Extract ordered scan values for one (satellite, band, event), applying C02 nightside filter."""
    sub = df[
        (df["satellite"] == satellite)
        & (df["band"] == band)
        & (df["event"] == event)
    ].copy()

    if band == "C02" and "is_nightside" in sub.columns:
        sub = sub[sub["is_nightside"].astype(bool)]

    if "time" in sub.columns:
        sub = sub.sort_values("time")

    vals = pd.to_numeric(sub[metric_col], errors="coerce").dropna().to_numpy(dtype=float)
    return vals


def compare_events_dataframe(
    df: pd.DataFrame,
    storm_events: tuple[str, ...] = STORM_EVENTS,
    control_events: tuple[str, ...] = CONTROL_EVENTS,
    metric_col: str = "outlier_rate_ppm",
    block_len: int = BLOCK_LEN_SCANS,
    n_boot: int = 2000,
    n_perm: int = 2000,
    seed: int = 42,
) -> pd.DataFrame:
    """Run formal event-vs-control comparisons per (satellite, band) with BH FDR adjustment."""
    rng = np.random.default_rng(seed)
    available_events = set(df["event"].dropna().unique())
    active_storms = [e for e in storm_events if e in available_events]
    active_controls = [c for c in control_events if c in available_events]

    pairs = (
        df[["satellite", "band"]]
        .dropna()
        .drop_duplicates()
        .sort_values(["satellite", "band"])
        .itertuples(index=False, name=None)
    )

    rows: list[dict[str, Any]] = []
    for satellite, band in pairs:
        for event in active_storms:
            event_vals = _filter_group_series(df, satellite, band, event, metric_col)
            if event_vals.size == 0:
                continue

            for control in active_controls:
                control_vals = _filter_group_series(df, satellite, band, control, metric_col)
                if control_vals.size == 0:
                    continue

                mean_event = float(np.mean(event_vals))
                mean_control = float(np.mean(control_vals))
                mean_diff = mean_event - mean_control

                ci_low, ci_high = _two_sample_block_bootstrap_ci(
                    event_vals,
                    control_vals,
                    block_len=block_len,
                    n_boot=n_boot,
                    seed=int(rng.integers(0, 2**31 - 1)),
                )
                p_val = circular_block_permutation_pvalue(
                    event_vals,
                    control_vals,
                    block_len=block_len,
                    n_perm=n_perm,
                    rng=rng,
                )

                rows.append(
                    {
                        "satellite": satellite,
                        "band": band,
                        "event": event,
                        "control": control,
                        "metric": metric_col,
                        "block_len_scans": block_len,
                        "n_event": int(event_vals.size),
                        "n_control": int(control_vals.size),
                        "mean_event": mean_event,
                        "mean_control": mean_control,
                        "mean_diff": mean_diff,
                        "ci_low": ci_low,
                        "ci_high": ci_high,
                        "p_value": p_val,
                    }
                )

    out_df = pd.DataFrame(rows)
    if out_df.empty:
        return out_df

    out_df["q_value"] = np.asarray(
        benjamini_hochberg_qvalues(out_df["p_value"].to_numpy(dtype=float)),
        dtype=float,
    )
    return out_df


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for formal event-vs-control statistical comparisons."""
    parser = argparse.ArgumentParser(
        description="Compute block-bootstrap CIs and permutation p/q-values for storm vs. control."
    )
    parser.add_argument(
        "--exports-dir",
        type=Path,
        default=DEFAULT_EXPORTS_DIR,
        help="Directory containing cached scan metric Parquet files.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Output CSV path (must stay inside data/exports/experimental/).",
    )
    parser.add_argument("--block-len", type=int, default=BLOCK_LEN_SCANS)
    parser.add_argument("--n-boot", type=int, default=2000)
    parser.add_argument("--n-perm", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    scans_df = load_scan_metrics(args.exports_dir)
    results_df = compare_events_dataframe(
        scans_df,
        block_len=args.block_len,
        n_boot=args.n_boot,
        n_perm=args.n_perm,
        seed=args.seed,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    results_df.to_csv(args.output, index=False)
    print(f"Wrote {len(results_df)} event-vs-control comparisons to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())