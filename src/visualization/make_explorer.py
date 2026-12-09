"""Generate Figure 7 (deep-night & event contrasts) and the offline HTML Dosimeter Explorer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

from src.analysis.stats import (
    DEEP_NIGHT_SZA_DEG,
    _fast_lag_correlations,
    _load_event_windows,
    reindex_to_utc_cadence,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
STYLE_PATH = PROJECT_ROOT / "src" / "visualization" / "plot_style.mplstyle"
DEFAULT_EXPORTS = PROJECT_ROOT / "data" / "exports"
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "config.yaml"
DEFAULT_G16_FLUX = PROJECT_ROOT / "data" / "swpc" / "goes16_swpc_flux.parquet"
DEFAULT_G18_FLUX = PROJECT_ROOT / "data" / "swpc" / "goes18_swpc_flux.parquet"
DEFAULT_FIG7 = PROJECT_ROOT / "figures" / "figure_7_deep_night_and_contrasts.png"
DEFAULT_HTML = PROJECT_ROOT / "docs" / "dosimeter_explorer.html"

EVENT_ORDER = ("baseline", "control_flare", "event_1", "event_2", "event_3")
EVENT_LABELS = {
    "baseline": "Quiet",
    "control_flare": "Flare ctrl",
    "event_1": "Event 1",
    "event_2": "Event 2",
    "event_3": "Event 3",
}


def _clean_float(val: Any) -> float | None:
    try:
        f = float(val)
        return f if np.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _load_optional_flux(path: Path | None) -> pd.DataFrame | None:
    if path is None or not path.is_file():
        return None
    df = pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path)
    df = df.copy()
    df["time"] = pd.to_datetime(df["time"], utc=True).astype("datetime64[ns, UTC]")
    return df.sort_values("time").reset_index(drop=True)


def _build_lag_curve_series(
    metrics: pd.DataFrame,
    g16_flux: pd.DataFrame | None,
    g18_flux: pd.DataFrame | None,
    windows: dict[str, tuple[pd.Timestamp, pd.Timestamp]],
    *,
    max_lag: int = 18,
) -> dict[str, dict[str, list[float | None]]]:
    """Compute gap-aware lag correlograms (-180..+180 min) for interactive plotting."""
    if g16_flux is None:
        return {}
    curves: dict[str, dict[str, list[float | None]]] = {}
    for event in EVENT_ORDER:
        if event not in windows:
            continue
        start_utc, end_utc = windows[event]
        ev_df = metrics[metrics["event"] == event]
        for sat in ("G16", "G18"):
            active_flux = g18_flux if (sat == "G18" and g18_flux is not None) else g16_flux
            for band, gate in (("C13", "C13_all"), ("C02", "C02_sza90"), ("C02", "C02_deep_sza105")):
                sub = ev_df[(ev_df["satellite"] == sat) & (ev_df["band"] == band)]
                if gate == "C02_sza90":
                    sub = sub[sub["is_nightside"].fillna(False).astype(bool)]
                elif gate == "C02_deep_sza105":
                    sza = pd.to_numeric(sub["roi_center_solar_zenith_deg"], errors="coerce")
                    sub = sub[sza >= DEEP_NIGHT_SZA_DEG]
                if sub.empty:
                    continue
                grid = reindex_to_utc_cadence(
                    sub,
                    active_flux,
                    start_utc,
                    end_utc,
                    response_columns=("outlier_rate_ppm", "single_pixel_rate_ppm"),
                )
                for resp in ("outlier_rate_ppm", "single_pixel_rate_ppm"):
                    y = pd.to_numeric(grid[resp], errors="coerce").to_numpy(float)
                    key = f"{event}|{sat}|{gate}|{resp}"
                    curves[key] = {}
                    for pred in ("xrsb_flux", "proton_gt10", "proton_gt50", "proton_gt100"):
                        x = pd.to_numeric(grid[pred], errors="coerce").to_numpy(float)
                        corrs, _ = _fast_lag_correlations(y, x, max_lag=max_lag)
                        curves[key][pred] = [_clean_float(v) for v in corrs]
    return curves


def save_deep_night_and_contrasts_figure(
    exports_dir: Path,
    output_path: Path,
    *,
    config_path: Path = DEFAULT_CONFIG,
    g16_flux_path: Path | None = DEFAULT_G16_FLUX,
    g18_flux_path: Path | None = DEFAULT_G18_FLUX,
) -> Path:
    """Render Figure 7: deep-night C02 breakdown, contrast CIs, and gap-aware lags."""
    metrics = pd.read_csv(exports_dir / "all_events_metrics.csv")
    metrics["time"] = pd.to_datetime(metrics["time"], utc=True).astype("datetime64[ns, UTC]")
    enhanced = pd.read_csv(exports_dir / "enhanced_stats_summary.csv")
    contrasts = pd.read_csv(exports_dir / "event_contrasts.csv")
    g16_flux = _load_optional_flux(g16_flux_path)
    g18_flux = _load_optional_flux(g18_flux_path)
    windows = _load_event_windows(config_path, metrics)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with plt.style.context(STYLE_PATH):
        plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False})
        fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.7), constrained_layout=True)

        # Panel A: G16 C02 Deep-Night (SZA >= 105 deg) mean outlier rates + 95% block CI
        ax0 = axes[0]
        deep_rows = enhanced[
            (enhanced["satellite"] == "G16")
            & (enhanced["band_gate"] == "C02_deep_sza105")
            & (enhanced["response_metric"] == "outlier_rate_ppm")
            & (enhanced["predictor"] == "proton_gt10")
        ].set_index("event")
        present = [ev for ev in EVENT_ORDER if ev in deep_rows.index]
        xs = np.arange(len(present))
        means = [float(deep_rows.loc[ev, "metric_mean_ppm"]) for ev in present]
        lows = [float(deep_rows.loc[ev, "metric_mean_ci_low_ppm"]) for ev in present]
        highs = [float(deep_rows.loc[ev, "metric_mean_ci_high_ppm"]) for ev in present]
        colors = [
            "#D55E00" if ev in {"event_1", "event_3"} else ("#E69F00" if ev == "event_2" else "#0072B2")
            for ev in present
        ]
        for i, ev in enumerate(present):
            ax0.bar(i, means[i], width=0.58, color=colors[i], alpha=0.82, edgecolor="#1f2328", lw=0.8)
            ax0.errorbar(
                i,
                means[i],
                yerr=[[max(0.0, means[i] - lows[i])], [max(0.0, highs[i] - means[i])]],
                fmt="none",
                ecolor="#1f2328",
                elinewidth=1.4,
                capsize=4,
                zorder=5,
            )
            ax0.annotate(
                f"{means[i]:.3f}",
                (i, highs[i]),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center",
                fontsize=8.2,
                fontweight="bold",
                color=colors[i],
            )
        ax0.set_xticks(xs, [EVENT_LABELS[ev] for ev in present], fontsize=8.8)
        ax0.set_ylabel("G16 C02 deep-night mean (ppm)")
        ax0.set_title("A. Deep-Night G16 C02 (SZA ≥ 105°)\nTwilight Outliers Removed", fontsize=10)
        ax0.set_ylim(0.0, max(highs or [0.08]) * 1.25)

        # Panel B: Direct Event-minus-Control 95% Block-Bootstrap Difference CIs (G16 Deep-Night C02)
        ax1 = axes[1]
        c_sub = contrasts[
            (contrasts["satellite"] == "G16")
            & (contrasts["band_gate"] == "C02_deep_sza105")
            & (contrasts["response_metric"] == "outlier_rate_ppm")
        ].copy()
        pair_order = [
            ("event_3", "control_flare", "Event 3 − Flare ctrl"),
            ("event_3", "baseline", "Event 3 − Quiet"),
            ("event_1", "control_flare", "Event 1 − Flare ctrl"),
            ("event_1", "baseline", "Event 1 − Quiet"),
            ("event_2", "control_flare", "Event 2 − Flare ctrl"),
            ("event_2", "baseline", "Event 2 − Quiet"),
            ("control_flare", "baseline", "Flare ctrl − Quiet"),
        ]
        y_pos = []
        y_lbls = []
        for idx, (tr, ct, lbl) in enumerate(pair_order):
            match = c_sub[(c_sub["treatment_event"] == tr) & (c_sub["control_event"] == ct)]
            if match.empty:
                continue
            r = match.iloc[0]
            diff = float(r["diff_mean_ppm"])
            lo = float(r["diff_ci_low_ppm"])
            hi = float(r["diff_ci_high_ppm"])
            sig = bool(r["ci_excludes_zero"])
            col = "#D55E00" if sig else "#57606a"
            ax1.errorbar(
                diff,
                idx,
                xerr=[[max(0.0, diff - lo)], [max(0.0, hi - diff)]],
                fmt="o",
                ms=6,
                lw=1.8,
                capsize=4,
                color=col,
            )
            y_pos.append(idx)
            y_lbls.append(lbl)
        ax1.axvline(0.0, color="#1f2328", lw=1.0, ls="--")
        ax1.set_yticks(y_pos, y_lbls, fontsize=8.5)
        ax1.invert_yaxis()
        ax1.set_xlabel("Δ Outlier rate (ppm, 95% block CI)")
        ax1.set_title("B. Direct Storm vs. Control Contrasts\n(G16 Deep-Night C02; Orange Excludes 0)", fontsize=10)

        # Panel C: Gap-aware UTC lag correlogram with max-|r| 95% permutation null envelope
        ax2 = axes[2]
        lags_min = np.arange(-18, 19) * 10
        curves = _build_lag_curve_series(metrics, g16_flux, g18_flux, windows, max_lag=18)
        series_specs = [
            ("event_1|G16|C13_all|outlier_rate_ppm", "proton_gt100", "E1 G16 C13 vs >100 MeV", "#0072B2", "-"),
            ("event_3|G16|C13_all|outlier_rate_ppm", "proton_gt100", "E3 G16 C13 vs >100 MeV", "#009E73", "-"),
            ("event_1|G18|C02_deep_sza105|outlier_rate_ppm", "proton_gt10", "E1 G18 C02≥105° vs G18 >10", "#D55E00", "--"),
        ]
        plotted = False
        null_bands = []
        for key, pred, lbl, col, ls in series_specs:
            vals = curves.get(key, {}).get(pred)
            if vals is None:
                continue
            arr = np.array([np.nan if v is None else v for v in vals], dtype=float)
            ax2.plot(lags_min, arr, color=col, ls=ls, lw=1.7, label=lbl)
            plotted = True
            ev, sat, gate, resp = key.split("|")
            erow = enhanced[
                (enhanced["event"] == ev)
                & (enhanced["satellite"] == sat)
                & (enhanced["band_gate"] == gate)
                & (enhanced["response_metric"] == resp)
                & (enhanced["predictor"] == pred)
            ]
            if not erow.empty and pd.notna(erow.iloc[0]["null_max_abs_r_95"]):
                null_bands.append(float(erow.iloc[0]["null_max_abs_r_95"]))

        if plotted and null_bands:
            med_null = float(np.median(null_bands))
            ax2.axhspan(-med_null, med_null, color="#57606a", alpha=0.14, label=f"Median 95% max-|r| null (±{med_null:.2f})")
        elif not plotted:
            # Fallback if SWPC parquet is absent on a clean checkout: bar plot of peak correlations
            sub_e = enhanced[
                (enhanced["event"] == "event_1")
                & (enhanced["satellite"] == "G16")
                & (enhanced["band_gate"] == "C13_all")
                & (enhanced["response_metric"] == "outlier_rate_ppm")
            ]
            ax2.bar(sub_e["predictor"], sub_e["peak_correlation"], color="#0072B2")
        ax2.axhline(0.0, color="#1f2328", lw=0.8)
        ax2.axvline(0.0, color="#1f2328", lw=0.8, ls=":")
        ax2.set_ylim(-1.05, 1.05)
        ax2.set_xlabel("Physical UTC lag (min; >0 predictor leads)")
        ax2.set_ylabel("Gap-aware Pearson r")
        ax2.set_title("C. Gap-Aware UTC Lag Correlograms\n(144-Slot Grid; Max-|r| Null Band)", fontsize=10)
        if plotted:
            ax2.legend(fontsize=7.2, loc="lower left")

        fig.suptitle(
            "Deep-Night C02 Separation, Direct Storm-vs-Control Contrasts & Gap-Aware UTC Lags",
            fontsize=12.0,
            fontweight="bold",
        )
        fig.savefig(output_path)
        plt.close(fig)
    return output_path


def _serialize_explorer_payload(
    exports_dir: Path,
    *,
    config_path: Path = DEFAULT_CONFIG,
    g16_flux_path: Path | None = DEFAULT_G16_FLUX,
    g18_flux_path: Path | None = DEFAULT_G18_FLUX,
) -> dict[str, Any]:
    metrics = pd.read_csv(exports_dir / "all_events_metrics.csv")
    metrics["time"] = pd.to_datetime(metrics["time"], utc=True).astype("datetime64[ns, UTC]")
    enhanced = pd.read_csv(exports_dir / "enhanced_stats_summary.csv")
    contrasts = pd.read_csv(exports_dir / "event_contrasts.csv")
    sgps_cmp_path = exports_dir / "g16_vs_g18_sgps_comparison.csv"
    sgps_cmp = pd.read_csv(sgps_cmp_path) if sgps_cmp_path.is_file() else pd.DataFrame()
    spatial_path = exports_dir / "g16_g18_spatial_independence.csv"
    spatial = pd.read_csv(spatial_path) if spatial_path.is_file() else pd.DataFrame()

    g16_flux = _load_optional_flux(g16_flux_path)
    g18_flux = _load_optional_flux(g18_flux_path)
    windows = _load_event_windows(config_path, metrics)

    # Compact per-event time series (10-min scan cadence)
    series: dict[str, dict[str, Any]] = {}
    for event in EVENT_ORDER:
        ev_df = metrics[metrics["event"] == event]
        if ev_df.empty:
            continue
        start_utc, end_utc = windows[event]
        ev_obj: dict[str, Any] = {
            "start": start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "scans": {},
            "flux": {},
        }
        for (sat, band), g in ev_df.groupby(["satellite", "band"]):
            g = g.sort_values("time")
            ev_obj["scans"][f"{sat}_{band}"] = [
                {
                    "t": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "h": round((ts - start_utc).total_seconds() / 3600.0, 3),
                    "sza": _clean_float(row.roi_center_solar_zenith_deg),
                    "night": bool(row.is_nightside) if pd.notna(row.is_nightside) else False,
                    "out": _clean_float(row.outlier_rate_ppm),
                    "sp": _clean_float(row.single_pixel_rate_ppm),
                    "st": _clean_float(row.multi_pixel_streak_rate_ppm),
                    "mad": _clean_float(row.bg_noise_mad),
                }
                for row, ts in zip(g.itertuples(index=False), g["time"])
            ]

        # 10-minute downsampled SWPC flux per spacecraft (if available)
        slots = pd.date_range(start_utc, end_utc - pd.Timedelta("10min"), freq="10min", tz="UTC") + pd.Timedelta("5min")
        slot_df = pd.DataFrame({"time": slots.astype("datetime64[ns, UTC]")})
        for sat_tag, flux_df in (("G16", g16_flux), ("G18", g18_flux)):
            if flux_df is None:
                continue
            joined = pd.merge_asof(
                slot_df,
                flux_df,
                on="time",
                direction="nearest",
                tolerance=pd.Timedelta("5min"),
            )
            ev_obj["flux"][sat_tag] = [
                {
                    "h": round((ts - start_utc).total_seconds() / 3600.0, 3),
                    "t": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "xrs": _clean_float(r.xrsb_flux),
                    "p10": _clean_float(r.proton_gt10),
                    "p50": _clean_float(r.proton_gt50),
                    "p100": _clean_float(r.proton_gt100),
                }
                for r, ts in zip(joined.itertuples(index=False), joined["time"])
            ]
        series[event] = ev_obj

    lag_curves = _build_lag_curve_series(metrics, g16_flux, g18_flux, windows, max_lag=18)

    def _df_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
        if frame.empty:
            return []
        cleaned = frame.where(pd.notna(frame), None)
        return cleaned.to_dict(orient="records")

    return {
        "events": [ev for ev in EVENT_ORDER if ev in series],
        "event_labels": EVENT_LABELS,
        "series": series,
        "enhanced_stats": _df_records(enhanced),
        "contrasts": _df_records(contrasts),
        "sgps_comparison": _df_records(sgps_cmp),
        "spatial_overlap": _df_records(spatial),
        "lag_curves": lag_curves,
        "lag_minutes": (np.arange(-18, 19) * 10).tolist(),
    }


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Dr. Equator — Interactive Secondary Dosimeter Explorer</title>
  <style>
    :root {
      --bg: #0f141b;
      --panel: #161d27;
      --card: #1c2532;
      --border: #2b3748;
      --text: #e6edf3;
      --muted: #8b949e;
      --blue: #56B4E9;
      --deep-blue: #0072B2;
      --vermilion: #D55E00;
      --green: #009E73;
      --orange: #E69F00;
      --purple: #CC79A7;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: "Segoe UI", "DejaVu Sans", Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
      padding: 18px 24px 36px;
    }
    header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      border-bottom: 2px solid var(--deep-blue);
      padding-bottom: 12px;
      margin-bottom: 16px;
    }
    header h1 { font-size: 22px; font-weight: 700; }
    header .sub { font-size: 13px; color: var(--muted); margin-top: 2px; }
    .nav-links a {
      color: var(--blue);
      text-decoration: none;
      font-size: 13px;
      font-weight: 600;
      border: 1px solid var(--border);
      background: var(--panel);
      padding: 6px 12px;
      border-radius: 6px;
      margin-left: 8px;
    }
    .nav-links a:hover { background: var(--card); }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: flex-end;
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px 16px;
      margin-bottom: 16px;
    }
    .ctrl-group { display: flex; flex-direction: column; gap: 4px; }
    .ctrl-group label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); font-weight: 700; }
    select, button {
      background: var(--card);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 7px 11px;
      font-size: 13.5px;
      cursor: pointer;
    }
    .toggle-row { display: flex; gap: 10px; align-items: center; padding-bottom: 4px; }
    .toggle-row label { text-transform: none; font-size: 13px; color: var(--text); display: flex; align-items: center; gap: 5px; cursor: pointer; }
    .kpis {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }
    .kpi {
      background: var(--panel);
      border: 1px solid var(--border);
      border-top: 3px solid var(--blue);
      border-radius: 8px;
      padding: 11px 14px;
    }
    .kpi .k-lbl { font-size: 11.5px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
    .kpi .k-val { font-size: 20px; font-weight: 700; margin-top: 4px; font-variant-numeric: tabular-nums; }
    .kpi .k-sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
    .grid-2 { display: grid; grid-template-columns: 1.35fr 1fr; gap: 16px; margin-bottom: 16px; }
    @media (max-width: 1020px) { .grid-2 { grid-template-columns: 1fr; } }
    .panel {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 14px 16px;
    }
    .panel h2 { font-size: 15px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }
    .panel .hint { font-size: 11.5px; color: var(--muted); font-weight: 400; }
    svg.chart { width: 100%; height: auto; display: block; background: #111720; border-radius: 6px; border: 1px solid #222d3b; }
    .legend { display: flex; flex-wrap: wrap; gap: 12px; font-size: 12px; margin: 6px 0 8px; color: var(--muted); }
    .legend span { display: inline-flex; align-items: center; gap: 5px; }
    .swatch { width: 12px; height: 3px; display: inline-block; border-radius: 2px; }
    table { width: 100%; border-collapse: collapse; font-size: 12.5px; margin-top: 8px; }
    th, td { padding: 7px 8px; border-bottom: 1px solid var(--border); text-align: left; }
    th { color: var(--muted); font-size: 11.5px; text-transform: uppercase; background: var(--card); }
    td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
    .badge { display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 700; }
    .badge-sig { background: rgba(213, 94, 0, 0.22); color: #ff8c42; border: 1px solid #D55E00; }
    .badge-ns { background: rgba(139, 148, 158, 0.16); color: #b1bac4; border: 1px solid #444c56; }
    .badge-warn { background: rgba(230, 159, 0, 0.2); color: #f6c445; border: 1px solid #E69F00; }
    .gallery { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; margin-top: 10px; }
    .gallery figure { background: var(--card); border: 1px solid var(--border); border-radius: 6px; padding: 8px; }
    .gallery img { width: 100%; height: 170px; object-fit: contain; background: #fff; border-radius: 4px; cursor: pointer; }
    .gallery figcaption { font-size: 11.5px; color: var(--muted); margin-top: 6px; }
    #tooltip {
      position: fixed; pointer-events: none; display: none; z-index: 99;
      background: rgba(15, 20, 27, 0.96); border: 1px solid var(--blue);
      border-radius: 6px; padding: 8px 10px; font-size: 12px; color: var(--text);
      box-shadow: 0 8px 24px rgba(0,0,0,0.45);
    }
    .footnote { font-size: 12px; color: var(--muted); margin-top: 14px; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Dr. Equator — Interactive Secondary Dosimeter Explorer</h1>
      <div class="sub">Offline-ready explorer synced to 2,878 GOES-16/18 ABI scans, spacecraft-matched SGPS protons, gap-aware UTC lags &amp; block-bootstrap contrasts</div>
    </div>
    <div class="nav-links">
      <a href="slides_v1.html">&larr; Back to Slide Deck</a>
      <a href="paper_draft.md">Paper Draft</a>
    </div>
  </header>

  <section class="controls">
    <div class="ctrl-group">
      <label for="eventSelect">Event Window</label>
      <select id="eventSelect"></select>
    </div>
    <div class="ctrl-group">
      <label for="gateSelect">Band &amp; Nightside Gate</label>
      <select id="gateSelect">
        <option value="C02_deep_sza105">C02 Deep Night (SZA &ge; 105&deg;)</option>
        <option value="C02_sza90">C02 All Night (SZA &gt; 90&deg;)</option>
        <option value="C13_all">C13 Thermal IR (24 h)</option>
      </select>
    </div>
    <div class="ctrl-group">
      <label for="metricSelect">Response Metric</label>
      <select id="metricSelect">
        <option value="outlier_rate_ppm">Total Outlier Rate (&gt;5&sigma; ppm)</option>
        <option value="single_pixel_rate_ppm">Single-Pixel Spike Rate (ppm)</option>
        <option value="multi_pixel_streak_rate_ppm">Multi-Pixel Streak Rate (ppm)</option>
      </select>
    </div>
    <div class="ctrl-group">
      <label for="predSelect">Lag Predictor</label>
      <select id="predSelect">
        <option value="proton_gt10">Reconstructed &gt;10 MeV (pfu)</option>
        <option value="proton_gt50">Reconstructed &gt;50 MeV (pfu)</option>
        <option value="proton_gt100">Reconstructed &gt;100 MeV (pfu)</option>
        <option value="xrsb_flux">GOES XRS-B (0.1–0.8 nm)</option>
      </select>
    </div>
    <div class="ctrl-group">
      <label>Satellites</label>
      <div class="toggle-row">
        <label><input type="checkbox" id="showG16" checked /> GOES-16 (75.2&deg;W)</label>
        <label><input type="checkbox" id="showG18" checked /> GOES-18 (137.0&deg;W)</label>
      </div>
    </div>
  </section>

  <section class="kpis" id="kpiRow"></section>

  <section class="grid-2">
    <div class="panel">
      <h2>1. Synchronized ABI Outlier Time Series <span class="hint" id="tsWindowLbl"></span></h2>
      <div class="legend">
        <span><i class="swatch" style="background:#56B4E9"></i>GOES-16 ABI</span>
        <span><i class="swatch" style="background:#D55E00"></i>GOES-18 ABI</span>
      </div>
      <svg id="abiChart" class="chart" viewBox="0 0 760 230"></svg>
      <h2 style="margin-top:12px;">Spacecraft-Matched SGPS Proton Flux (log10 pfu) <span class="hint">10-min UTC cadence</span></h2>
      <div class="legend">
        <span><i class="swatch" style="background:#E69F00"></i>G16 &gt;10 MeV</span>
        <span><i class="swatch" style="background:#009E73"></i>G18 &gt;10 MeV</span>
        <span><i class="swatch" style="background:#CC79A7"></i>G16 &gt;100 MeV</span>
        <span><i class="swatch" style="background:#56B4E9"></i>G18 &gt;100 MeV</span>
      </div>
      <svg id="fluxChart" class="chart" viewBox="0 0 760 200"></svg>
    </div>

    <div class="panel">
      <h2>2. Direct Event-vs-Control Contrasts <span class="hint">95% block-bootstrap CI</span></h2>
      <svg id="contrastChart" class="chart" viewBox="0 0 540 230"></svg>
      <h2 style="margin-top:12px;">3. Gap-Aware UTC Lag Correlogram <span class="hint">&plusmn;180 min (&gt;0 predictor leads)</span></h2>
      <svg id="lagChart" class="chart" viewBox="0 0 540 200"></svg>
    </div>
  </section>

  <section class="grid-2">
    <div class="panel">
      <h2>4. Gap-Aware Max-Lag Permutation Summary <span class="hint">Filtered to selected window &amp; gate</span></h2>
      <div style="overflow-x:auto;">
        <table id="statsTable">
          <thead>
            <tr>
              <th>Sat (Flux)</th>
              <th>Predictor</th>
              <th class="num">Scans</th>
              <th class="num">Lag (min)</th>
              <th class="num">Peak r</th>
              <th class="num">Max-Lag p</th>
              <th class="num">FDR q (fam)</th>
              <th>Boundary</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>

    <div class="panel">
      <h2>5. Cross-Spacecraft GOES-16 vs. GOES-18 Audit <span class="hint">SGPS flux &amp; spatial overlap</span></h2>
      <div style="overflow-x:auto;">
        <table id="sgpsTable">
          <thead>
            <tr>
              <th>Channel</th>
              <th class="num">G16 Peak</th>
              <th class="num">G18 Peak</th>
              <th class="num">G18/G16</th>
              <th class="num">Pearson r</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
      <div id="spatialSummary" class="footnote"></div>
    </div>
  </section>

  <section class="panel">
    <h2>6. Publication Figures &amp; Pixel-Level Visual Stamps <span class="hint">Click any figure to open full-resolution PNG</span></h2>
    <div class="gallery">
      <figure><a href="../figures/figure_1_method_and_injection.png" target="_blank"><img src="../figures/figure_1_method_and_injection.png" alt="Figure 1" /></a><figcaption><strong>Fig 1.</strong> Locked 105&deg;W ROI &amp; empirical baseline recovery curves (95% Wilson CI).</figcaption></figure>
      <figure><a href="../figures/figure_2_event1_timeseries.png" target="_blank"><img src="../figures/figure_2_event1_timeseries.png" alt="Figure 2" /></a><figcaption><strong>Fig 2.</strong> Event 1 multi-panel XRS-B, ABI outlier rates &amp; reconstructed SGPS protons.</figcaption></figure>
      <figure><a href="../figures/figure_3_event_comparison.png" target="_blank"><img src="../figures/figure_3_event_comparison.png" alt="Figure 3" /></a><figcaption><strong>Fig 3.</strong> Five-window G16 C13 group means and 95% moving-block bootstrap intervals.</figcaption></figure>
      <figure><a href="../figures/figure_4_cross_validation_and_lags.png" target="_blank"><img src="../figures/figure_4_cross_validation_and_lags.png" alt="Figure 4" /></a><figcaption><strong>Fig 4.</strong> Co-temporal G16/G18 C13 scatter and selected-lag Pearson correlations.</figcaption></figure>
      <figure><a href="../figures/figure_5_detector_snow_stamp.png" target="_blank"><img src="../figures/figure_5_detector_snow_stamp.png" alt="Figure 5" /></a><figcaption><strong>Fig 5.</strong> Native 0.5 km deep-night C02 stamp: baseline (0 hits) vs. May 11 (+31.3&sigma; 2-px cluster).</figcaption></figure>
      <figure><a href="../figures/figure_6_destripe_diagnostic.png" target="_blank"><img src="../figures/figure_6_destripe_diagnostic.png" alt="Figure 6" /></a><figcaption><strong>Fig 6.</strong> Sigma-clipped column/row ADC de-striping (&gt;99.6% column bias reduction, +32.9&sigma; SNR).</figcaption></figure>
      <figure><a href="../figures/figure_7_deep_night_and_contrasts.png" target="_blank"><img src="../figures/figure_7_deep_night_and_contrasts.png" alt="Figure 7" /></a><figcaption><strong>Fig 7.</strong> Deep-night C02 separation, storm-vs-control contrast CIs, and gap-aware UTC lags.</figcaption></figure>
    </div>
  </section>

  <div id="tooltip"></div>

  <script id="explorer-data" type="application/json">__PAYLOAD_JSON__</script>
  <script>
    const DATA = JSON.parse(document.getElementById("explorer-data").textContent);
    const evSel = document.getElementById("eventSelect");
    const gateSel = document.getElementById("gateSelect");
    const metricSel = document.getElementById("metricSelect");
    const predSel = document.getElementById("predSelect");
    const showG16 = document.getElementById("showG16");
    const showG18 = document.getElementById("showG18");
    const tooltip = document.getElementById("tooltip");

    const METRIC_KEY = {
      outlier_rate_ppm: "out",
      single_pixel_rate_ppm: "sp",
      multi_pixel_streak_rate_ppm: "st",
    };

    DATA.events.forEach((ev) => {
      const opt = document.createElement("option");
      opt.value = ev;
      opt.textContent = `${DATA.event_labels[ev] || ev} (${ev})`;
      if (ev === "event_1") opt.selected = true;
      evSel.appendChild(opt);
    });

    function fmtNum(v, digits = 3) {
      if (v === null || v === undefined || Number.isNaN(v)) return "—";
      if (Math.abs(v) >= 1000) return v.toLocaleString("en-US", { maximumFractionDigits: 1 });
      if (Math.abs(v) > 0 && Math.abs(v) < 0.001) return v.toExponential(2);
      return v.toFixed(digits);
    }

    function filterScans(scans, gate) {
      if (!scans) return [];
      if (gate === "C13_all") return scans;
      if (gate === "C02_sza90") return scans.filter((d) => d.night);
      return scans.filter((d) => d.sza !== null && d.sza >= 105.0);
    }

    function svgEl(tag, attrs = {}, text = null) {
      const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
      Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, String(v)));
      if (text !== null) el.textContent = text;
      return el;
    }

    function showTip(evt, html) {
      tooltip.innerHTML = html;
      tooltip.style.display = "block";
      tooltip.style.left = `${Math.min(window.innerWidth - 260, evt.clientX + 14)}px`;
      tooltip.style.top = `${Math.max(10, evt.clientY - 12)}px`;
    }
    function hideTip() { tooltip.style.display = "none"; }

    function drawAbiChart(ev, gate, metric) {
      const svg = document.getElementById("abiChart");
      svg.innerHTML = "";
      const band = gate === "C13_all" ? "C13" : "C02";
      const mKey = METRIC_KEY[metric];
      const s16 = showG16.checked ? filterScans(DATA.series[ev].scans[`G16_${band}`], gate) : [];
      const s18 = showG18.checked ? filterScans(DATA.series[ev].scans[`G18_${band}`], gate) : [];
      const allVals = [...s16, ...s18].map((d) => d[mKey]).filter((v) => v !== null);
      const yMax = Math.max(allVals.length ? Math.max(...allVals) * 1.15 : 1, 1e-4);

      const pad = { l: 58, r: 16, t: 14, b: 28 }, W = 760, H = 230;
      const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
      const sx = (h) => pad.l + (h / 24.0) * pw;
      const sy = (v) => pad.t + ph - (v / yMax) * ph;

      for (let i = 0; i <= 4; i++) {
        const yv = (yMax * i) / 4;
        const yp = sy(yv);
        svg.appendChild(svgEl("line", { x1: pad.l, x2: W - pad.r, y1: yp, y2: yp, stroke: "#222d3b", "stroke-dasharray": "3,3" }));
        svg.appendChild(svgEl("text", { x: pad.l - 6, y: yp + 4, fill: "#8b949e", "font-size": 10.5, "text-anchor": "end" }, fmtNum(yv, yMax < 1 ? 3 : 1)));
      }
      for (let h = 0; h <= 24; h += 4) {
        const xp = sx(h);
        svg.appendChild(svgEl("line", { x1: xp, x2: xp, y1: pad.t, y2: H - pad.b, stroke: "#1f2a38" }));
        svg.appendChild(svgEl("text", { x: xp, y: H - 8, fill: "#8b949e", "font-size": 10.5, "text-anchor": "middle" }, `+${h}h`));
      }

      [["G16", s16, "#56B4E9"], ["G18", s18, "#D55E00"]].forEach(([sat, pts, color]) => {
        const valid = pts.filter((d) => d[mKey] !== null);
        if (!valid.length) return;
        const dPath = valid.map((d, i) => `${i === 0 ? "M" : "L"}${sx(d.h).toFixed(1)},${sy(d[mKey]).toFixed(1)}`).join(" ");
        svg.appendChild(svgEl("path", { d: dPath, fill: "none", stroke: color, "stroke-width": 1.8 }));
        valid.forEach((d) => {
          const c = svgEl("circle", { cx: sx(d.h), cy: sy(d[mKey]), r: 2.8, fill: color, opacity: 0.9 });
          c.addEventListener("mousemove", (e) => showTip(e, `<strong>${sat} ${band}</strong> · ${d.t}<br/>Rate: <b>${fmtNum(d[mKey], 4)} ppm</b><br/>SZA: ${fmtNum(d.sza, 1)}&deg; | &sigma;<sub>MAD</sub>: ${fmtNum(d.mad, 3)}`));
          c.addEventListener("mouseleave", hideTip);
          svg.appendChild(c);
        });
      });
    }

    function drawFluxChart(ev) {
      const svg = document.getElementById("fluxChart");
      svg.innerHTML = "";
      const f16 = DATA.series[ev].flux.G16 || [];
      const f18 = DATA.series[ev].flux.G18 || [];
      if (!f16.length && !f18.length) {
        svg.appendChild(svgEl("text", { x: 380, y: 105, fill: "#8b949e", "font-size": 13, "text-anchor": "middle" }, "SWPC Parquet not bundled in this clean checkout"));
        return;
      }
      const traces = [
        ["G16 >10 MeV", f16, "p10", "#E69F00"],
        ["G18 >10 MeV", f18, "p10", "#009E73"],
        ["G16 >100 MeV", f16, "p100", "#CC79A7"],
        ["G18 >100 MeV", f18, "p100", "#56B4E9"],
      ];
      const logs = [];
      traces.forEach(([, pts, k]) => pts.forEach((d) => { if (d[k] > 0) logs.push(Math.log10(d[k])); }));
      const lo = Math.floor(Math.min(...logs, -1));
      const hi = Math.ceil(Math.max(...logs, 2));
      const pad = { l: 58, r: 16, t: 12, b: 26 }, W = 760, H = 200;
      const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
      const sx = (h) => pad.l + (h / 24.0) * pw;
      const sy = (lv) => pad.t + ph - ((lv - lo) / Math.max(1, hi - lo)) * ph;

      for (let e = lo; e <= hi; e++) {
        const yp = sy(e);
        svg.appendChild(svgEl("line", { x1: pad.l, x2: W - pad.r, y1: yp, y2: yp, stroke: "#222d3b", "stroke-dasharray": "3,3" }));
        svg.appendChild(svgEl("text", { x: pad.l - 6, y: yp + 4, fill: "#8b949e", "font-size": 10.5, "text-anchor": "end" }, `10^${e}`));
      }
      for (let h = 0; h <= 24; h += 4) {
        const xp = sx(h);
        svg.appendChild(svgEl("text", { x: xp, y: H - 7, fill: "#8b949e", "font-size": 10.5, "text-anchor": "middle" }, `+${h}h`));
      }
      traces.forEach(([lbl, pts, k, color]) => {
        const valid = pts.filter((d) => d[k] !== null && d[k] > 0);
        if (!valid.length) return;
        const path = valid.map((d, i) => `${i === 0 ? "M" : "L"}${sx(d.h).toFixed(1)},${sy(Math.log10(d[k])).toFixed(1)}`).join(" ");
        svg.appendChild(svgEl("path", { d: path, fill: "none", stroke: color, "stroke-width": 1.6 }));
      });
    }

    function drawContrastChart(gate, metric) {
      const svg = document.getElementById("contrastChart");
      svg.innerHTML = "";
      const sat = showG16.checked ? "G16" : "G18";
      const rows = DATA.contrasts.filter((r) => r.satellite === sat && r.band_gate === gate && r.response_metric === metric);
      if (!rows.length) {
        svg.appendChild(svgEl("text", { x: 270, y: 115, fill: "#8b949e", "font-size": 13, "text-anchor": "middle" }, "No contrasts available for this selection"));
        return;
      }
      const vals = rows.flatMap((r) => [r.diff_ci_low_ppm, r.diff_ci_high_ppm, 0]).filter((v) => v !== null);
      const minX = Math.min(...vals), maxX = Math.max(...vals);
      const span = Math.max(maxX - minX, 1e-4);
      const lo = minX - 0.1 * span, hi = maxX + 0.1 * span;
      const pad = { l: 148, r: 18, t: 14, b: 28 }, W = 540, H = 230;
      const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
      const sx = (v) => pad.l + ((v - lo) / (hi - lo)) * pw;
      const step = ph / rows.length;

      svg.appendChild(svgEl("line", { x1: sx(0), x2: sx(0), y1: pad.t, y2: H - pad.b, stroke: "#8b949e", "stroke-dasharray": "4,3" }));
      rows.forEach((r, i) => {
        const y = pad.t + step * (i + 0.5);
        const col = r.ci_excludes_zero ? "#D55E00" : "#56B4E9";
        const lbl = `${DATA.event_labels[r.treatment_event] || r.treatment_event} − ${DATA.event_labels[r.control_event] || r.control_event}`;
        svg.appendChild(svgEl("text", { x: pad.l - 8, y: y + 4, fill: "#e6edf3", "font-size": 11, "text-anchor": "end" }, lbl));
        svg.appendChild(svgEl("line", { x1: sx(r.diff_ci_low_ppm), x2: sx(r.diff_ci_high_ppm), y1: y, y2: y, stroke: col, "stroke-width": 2.4 }));
        const dot = svgEl("circle", { cx: sx(r.diff_mean_ppm), cy: y, r: 4.2, fill: col });
        dot.addEventListener("mousemove", (e) => showTip(e, `<strong>${sat} · ${lbl}</strong><br/>&Delta; mean: <b>${fmtNum(r.diff_mean_ppm, 4)} ppm</b><br/>95% CI: [${fmtNum(r.diff_ci_low_ppm, 4)}, ${fmtNum(r.diff_ci_high_ppm, 4)}]`));
        dot.addEventListener("mouseleave", hideTip);
        svg.appendChild(dot);
      });
      svg.appendChild(svgEl("text", { x: pad.l + pw / 2, y: H - 6, fill: "#8b949e", "font-size": 10.5, "text-anchor": "middle" }, `${sat} Δ rate (ppm; orange CI excludes 0)`));
    }

    function drawLagChart(ev, gate, metric, pred) {
      const svg = document.getElementById("lagChart");
      svg.innerHTML = "";
      const effMetric = metric === "multi_pixel_streak_rate_ppm" ? "outlier_rate_ppm" : metric;
      const pad = { l: 46, r: 16, t: 14, b: 26 }, W = 540, H = 200;
      const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
      const sx = (m) => pad.l + ((m + 180) / 360) * pw;
      const sy = (r) => pad.t + ph - ((r + 1) / 2) * ph;

      svg.appendChild(svgEl("line", { x1: pad.l, x2: W - pad.r, y1: sy(0), y2: sy(0), stroke: "#444c56" }));
      svg.appendChild(svgEl("line", { x1: sx(0), x2: sx(0), y1: pad.t, y2: H - pad.b, stroke: "#444c56", "stroke-dasharray": "3,3" }));
      [-1, -0.5, 0, 0.5, 1].forEach((rv) => {
        svg.appendChild(svgEl("text", { x: pad.l - 6, y: sy(rv) + 4, fill: "#8b949e", "font-size": 10, "text-anchor": "end" }, rv.toFixed(1)));
      });
      [-180, -90, 0, 90, 180].forEach((lm) => {
        svg.appendChild(svgEl("text", { x: sx(lm), y: H - 7, fill: "#8b949e", "font-size": 10, "text-anchor": "middle" }, `${lm}m`));
      });

      let drawn = false;
      [["G16", showG16.checked, "#56B4E9"], ["G18", showG18.checked, "#D55E00"]].forEach(([sat, enabled, col]) => {
        if (!enabled) return;
        const key = `${ev}|${sat}|${gate}|${effMetric}`;
        const arr = (DATA.lag_curves[key] || {})[pred];
        if (!arr) return;
        const pts = DATA.lag_minutes.map((m, i) => [m, arr[i]]).filter(([, r]) => r !== null);
        if (!pts.length) return;
        drawn = true;
        const dPath = pts.map(([m, r], i) => `${i === 0 ? "M" : "L"}${sx(m).toFixed(1)},${sy(r).toFixed(1)}`).join(" ");
        svg.appendChild(svgEl("path", { d: dPath, fill: "none", stroke: col, "stroke-width": 2.0 }));
      });
      if (!drawn) {
        svg.appendChild(svgEl("text", { x: W / 2, y: H / 2, fill: "#8b949e", "font-size": 12, "text-anchor": "middle" }, "No lag curve (constant series or SWPC flux absent)"));
      }
    }

    function render() {
      const ev = evSel.value;
      const gate = gateSel.value;
      const metric = metricSel.value;
      const pred = predSel.value;
      const effMetric = metric === "multi_pixel_streak_rate_ppm" ? "outlier_rate_ppm" : metric;
      document.getElementById("tsWindowLbl").textContent = `${DATA.series[ev].start} → ${DATA.series[ev].end}`;

      const eRows = DATA.enhanced_stats.filter((r) => r.event === ev && r.band_gate === gate && r.response_metric === effMetric);
      const g16Row = eRows.find((r) => r.satellite === "G16" && r.predictor === pred);
      const g18Row = eRows.find((r) => r.satellite === "G18" && r.predictor === pred);

      const kpiHtml = [
        { lbl: "G16 Mean Rate", val: g16Row ? `${fmtNum(g16Row.metric_mean_ppm, 3)} ppm` : "—", sub: g16Row ? `95% CI [${fmtNum(g16Row.metric_mean_ci_low_ppm, 3)}, ${fmtNum(g16Row.metric_mean_ci_high_ppm, 3)}]` : "" },
        { lbl: "G18 Mean Rate", val: g18Row ? `${fmtNum(g18Row.metric_mean_ppm, 3)} ppm` : "—", sub: g18Row ? `95% CI [${fmtNum(g18Row.metric_mean_ci_low_ppm, 3)}, ${fmtNum(g18Row.metric_mean_ci_high_ppm, 3)}]` : "" },
        { lbl: "G16 Gap-Aware Peak r", val: g16Row ? fmtNum(g16Row.peak_correlation, 3) : "—", sub: g16Row ? `Lag ${g16Row.peak_lag_minutes} min | max-lag p=${fmtNum(g16Row.max_lag_p_value, 4)}` : "" },
        { lbl: "G18 Gap-Aware Peak r", val: g18Row ? fmtNum(g18Row.peak_correlation, 3) : "—", sub: g18Row ? `Flux=${g18Row.flux_source} | max-lag p=${fmtNum(g18Row.max_lag_p_value, 4)}` : "" },
      ].map((k) => `<div class="kpi"><div class="k-lbl">${k.lbl}</div><div class="k-val">${k.val}</div><div class="k-sub">${k.sub}</div></div>`).join("");
      document.getElementById("kpiRow").innerHTML = kpiHtml;

      drawAbiChart(ev, gate, metric);
      drawFluxChart(ev);
      drawContrastChart(gate, metric);
      drawLagChart(ev, gate, metric, pred);

      const tbody = document.querySelector("#statsTable tbody");
      tbody.innerHTML = eRows.map((r) => `
        <tr>
          <td><strong>${r.satellite}</strong> <span style="color:#8b949e">(${r.flux_source})</span></td>
          <td><code>${r.predictor}</code></td>
          <td class="num">${r.n_observed_scans}/${r.n_grid_slots}</td>
          <td class="num">${r.peak_lag_minutes}</td>
          <td class="num">${fmtNum(r.peak_correlation, 3)}</td>
          <td class="num">${fmtNum(r.max_lag_p_value, 4)}</td>
          <td class="num"><span class="badge ${r.max_lag_fdr_q_family !== null && r.max_lag_fdr_q_family < 0.05 ? "badge-sig" : "badge-ns"}">${fmtNum(r.max_lag_fdr_q_family, 4)}</span></td>
          <td>${r.hits_search_boundary ? '<span class="badge badge-warn">Edge</span>' : "Interior"}</td>
        </tr>`).join("");

      const sgpsRows = DATA.sgps_comparison.filter((r) => r.window === ev);
      document.querySelector("#sgpsTable tbody").innerHTML = sgpsRows.map((r) => `
        <tr>
          <td><code>${r.channel}</code></td>
          <td class="num">${fmtNum(r.g16_peak, 2)}</td>
          <td class="num">${fmtNum(r.g18_peak, 2)}</td>
          <td class="num">${fmtNum(r.g18_to_g16_peak_ratio, 2)}&times;</td>
          <td class="num">${fmtNum(r.pearson_r, 4)}</td>
        </tr>`).join("");

      const band = gate === "C13_all" ? "C13" : "C02";
      const sp = DATA.spatial_overlap.find((r) => r.event === ev && r.band === band);
      document.getElementById("spatialSummary").textContent = sp
        ? `G16/G18 ${band} spatial overlap (${ev}): ${sp.matched_scan_pairs} paired scans, shared ROI support = ${fmtNum(sp.mean_roi_support_overlap_fraction, 3)}, temporal rate r = ${fmtNum(sp.temporal_spike_rate_correlation, 4)}, mean Jaccard = ${fmtNum(sp.mean_spatial_jaccard, 3)}, coincident-cell fraction = ${fmtNum(sp.mean_coincident_cell_fraction, 3)}.`
        : "";
    }

    [evSel, gateSel, metricSel, predSel, showG16, showG18].forEach((el) => el.addEventListener("change", render));
    render();
  </script>
</body>
</html>
"""


def build_explorer_html(
    exports_dir: str | Path = DEFAULT_EXPORTS,
    output_path: str | Path = DEFAULT_HTML,
    *,
    config_path: str | Path = DEFAULT_CONFIG,
    g16_flux_path: str | Path | None = DEFAULT_G16_FLUX,
    g18_flux_path: str | Path | None = DEFAULT_G18_FLUX,
) -> Path:
    """Build the self-contained offline interactive HTML Dosimeter Explorer."""
    payload = _serialize_explorer_payload(
        Path(exports_dir),
        config_path=Path(config_path),
        g16_flux_path=Path(g16_flux_path) if g16_flux_path else None,
        g18_flux_path=Path(g18_flux_path) if g18_flux_path else None,
    )
    safe_json = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", safe_json)
    destination = Path(output_path)
    if not destination.is_absolute():
        destination = PROJECT_ROOT / destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html, encoding="utf-8")
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate Figure 7 and the interactive HTML Secondary Dosimeter Explorer."
    )
    parser.add_argument("--exports-dir", type=Path, default=DEFAULT_EXPORTS)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--g16-flux", type=Path, default=DEFAULT_G16_FLUX)
    parser.add_argument("--g18-flux", type=Path, default=DEFAULT_G18_FLUX)
    parser.add_argument("--figure-output", type=Path, default=DEFAULT_FIG7)
    parser.add_argument("--html-output", type=Path, default=DEFAULT_HTML)
    args = parser.parse_args(argv)
    try:
        fig_path = save_deep_night_and_contrasts_figure(
            args.exports_dir,
            args.figure_output,
            config_path=args.config,
            g16_flux_path=args.g16_flux,
            g18_flux_path=args.g18_flux,
        )
        html_path = build_explorer_html(
            args.exports_dir,
            args.html_output,
            config_path=args.config,
            g16_flux_path=args.g16_flux,
            g18_flux_path=args.g18_flux,
        )
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Saved Figure 7: {fig_path}")
    print(f"Saved Interactive Explorer: {html_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
