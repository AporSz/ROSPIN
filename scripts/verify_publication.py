"""Check the paper against tracked exports and, optionally, fresh NOAA data."""

import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import pandas as pd
import yaml

from src.analysis.stats import PREDICTORS, build_stats_summary


ROOT = Path(__file__).resolve().parents[1]
EXPORTS = ROOT / "data/exports"
GROUP = ["event", "satellite", "band"]


def table(paper, header):
    """Read a simple Markdown table by its unique header prefix."""
    lines = paper.splitlines()
    index = next(i for i, line in enumerate(lines) if line.startswith(header))
    for line in lines[index + 2:]:
        if not line.startswith("|"):
            break
        yield tuple(cell.strip().strip("`") for cell in line.strip("|").split("|"))


def compare(label, actual, expected):
    if sorted(actual) != sorted(expected):
        difference = set(actual) ^ set(expected)
        raise ValueError(f"{label} differs in the paper and exports: {sorted(difference)[:2]}")


def check_tables(paper, metrics, stats):
    if "fdr_q_value" not in stats:
        raise ValueError("Statistical export is missing FDR-adjusted q-values")
    eligible = metrics[(metrics.band != "C02") | metrics.is_nightside]
    groups = eligible.groupby(GROUP).outlier_rate_ppm
    means = []
    lags = []
    for key, rows in stats.groupby(GROUP):
        values = groups.get_group(key).dropna()
        row = rows.iloc[0]
        if set(rows.predictor) != set(PREDICTORS) or len(rows) != len(PREDICTORS):
            raise ValueError(f"Missing or duplicate predictors for {key}")
        if any(rows[c].nunique(dropna=False) != 1 for c in rows if c.startswith("metric_mean")):
            raise ValueError(f"Inconsistent group summaries for {key}")
        if f"{values.mean():.6f}" != f"{row.metric_mean_ppm:.6f}":
            raise ValueError(f"Scan mean differs from the statistical export for {key}")
        interval = f"[{row.metric_mean_ci_low_ppm:.6f}, {row.metric_mean_ci_high_ppm:.6f}]"
        means.append((*key, str(len(values)), f"{row.metric_mean_ppm:.6f}", interval))
        for r in rows.itertuples():
            lags.append((*key, r.predictor, str(r.n_pairs), str(r.peak_lag_minutes),
                         f"{r.peak_correlation:.6f}", f"{r.circular_shift_p_value:.6f}",
                         f"{r.fdr_q_value:.6f}"))
    if len(means) != groups.ngroups:
        raise ValueError("Some scan groups have no statistics")
    compare("Group means", list(table(paper, "| Event | Sat. | Band | Scans")), means)
    compare("Lag table", list(table(paper, "| Event | Sat. | Band | Predictor")), lags)
    print(f"Verified {len(metrics)} scan rows, {len(means)} means and {len(lags)} lag rows.")


def check_peaks(paper, flux):
    events = yaml.safe_load((ROOT / "config/config.yaml").read_text(encoding="utf8"))["events"]
    data = flux.set_index("time").sort_index()
    rows = list(table(paper, "| Window ID |"))
    compare("Event windows", [r[0] for r in rows], list(events))
    for name, _, dates, flare, xray, *protons in rows:
        start, end = (pd.Timestamp(events[name][k]) for k in ("start", "end"))
        if any(t.strftime("%Y-%m-%dT%H:%MZ") not in dates for t in (start, end)):
            raise ValueError(f"Incorrect window dates for {name}")
        window = data[(data.index >= start) & (data.index < end)]
        for column, cell in zip(PREDICTORS, [flare, *protons], strict=True):
            peak_time = window[column].idxmax()
            peak = window.loc[peak_time, column]
            if column == "xrsb_flux":
                mantissa, exponent = re.fullmatch(
                    r"\$([\d.]+) \\times 10\^\{(-?\d+)\}\$", xray
                ).groups()
                printed = float(mantissa) * 10 ** int(exponent)
            else:
                printed = float(cell.split("`")[0])
            if (f"{peak:.6g}" != f"{printed:.6g}"
                    or peak_time.strftime("%m-%d %H:%MZ") not in cell):
                raise ValueError(f"{name} {column} peak differs: {peak:.6g} at {peak_time}")
    print(f"Verified {len(rows) * len(PREDICTORS)} peak values and UTC times.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flux", type=Path, help="One-minute GOES-16 flux Parquet file")
    args = parser.parse_args()
    paper = (ROOT / "docs/paper_draft.md").read_text(encoding="utf8")
    metrics = pd.read_csv(EXPORTS / "all_events_metrics.csv")
    stats = pd.read_csv(EXPORTS / "stats_summary.csv")
    check_tables(paper, metrics, stats)
    if args.flux:
        check_peaks(paper, pd.read_parquet(args.flux))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "metrics.parquet"
            metrics.to_parquet(path, index=False)
            fresh = build_stats_summary(path, args.flux)
        pd.testing.assert_frame_equal(fresh, stats, rtol=1e-9, atol=1e-10)
        print("Recomputed statistics match the published export.")


if __name__ == "__main__":
    main()
