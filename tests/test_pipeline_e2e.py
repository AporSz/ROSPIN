from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from src.analysis.metrics import process_event_scans
from src.analysis.stats import build_stats_summary
from src.visualization.make_figures import make_figures


PROJECTION = {
    "perspective_point_height": 35_786_023.0,
    "semi_major_axis": 6_378_137.0,
    "semi_minor_axis": 6_356_752.31414,
    "longitude_of_projection_origin": -75.0,
}
ROI = {
    "roi_lat_min": -5.0, "roi_lat_max": 5.0,
    "roi_lon_min": -110.0, "roi_lon_max": -100.0,
}


def _write_scan(path: Path, timestamp: pd.Timestamp, seed: int, longitude: float) -> None:
    rng = np.random.default_rng(seed)
    rad = rng.normal(1.0, 0.1, size=(64, 64)).astype(np.float32)
    dqf = np.zeros((64, 64), dtype=np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    projection = dict(PROJECTION, longitude_of_projection_origin=longitude)
    ds = xr.Dataset(
        {
            "Rad": (("y", "x"), rad),
            "DQF": (("y", "x"), dqf),
            "goes_imager_projection": ((), np.int32(0), projection),
        },
        coords={
            "t": np.datetime64(timestamp.tz_convert("UTC").tz_localize(None)),
            "y": np.arange(64, dtype=float),
            "x": np.arange(64, dtype=float),
        },
        attrs=ROI,
    )
    ds.to_netcdf(path, engine="h5netcdf")


def test_offline_metrics_stats_and_figure_pipeline(tmp_path):
    processed = tmp_path / "processed"
    exports = tmp_path / "exports"
    exports.mkdir()
    start = pd.Timestamp("2024-05-11T03:00:00Z")
    group_specs = [
        ("event_1", "G16", "C13", -75.0),
        ("event_1", "G18", "C13", -137.0),
        ("event_1", "G16", "C02", -75.0),
        ("baseline", "G16", "C02", -75.0),
        ("baseline", "G16", "C13", -75.0),
        ("control_flare", "G16", "C13", -75.0),
    ]
    for group_index, (event, satellite, band, longitude) in enumerate(group_specs):
        for index in range(12):
            timestamp = start + pd.Timedelta(minutes=10 * index)
            path = (
                processed / event / satellite / band
                / f"scan_{timestamp.strftime('%Y%m%dT%H%M')}.nc"
            )
            _write_scan(path, timestamp, group_index * 100 + index, longitude)

    metrics = process_event_scans(processed)
    assert len(metrics) == 72
    c02 = metrics[(metrics["event"] == "event_1") & (metrics["band"] == "C02")]
    assert c02["is_nightside"].all()
    assert c02["roi_center_solar_zenith_deg"].gt(90).all()
    assert set(metrics["projection_longitude_deg"].dropna()) == {-75.0, -137.0}
    metrics["time"] = pd.to_datetime(metrics["time"], utc=True).astype(
        "datetime64[us, UTC]"
    )
    metrics_path = exports / "all_events_metrics.parquet"
    metrics.to_parquet(metrics_path, index=False)
    metrics.to_csv(exports / "all_events_metrics.csv", index=False)

    flux_times = pd.date_range("2024-05-11T02:00:00Z", periods=300, freq="1min")
    flux = pd.DataFrame({
        "time": flux_times,
        "xrsb_flux": 1e-6 + np.sin(np.arange(300) / 10) ** 2 * 1e-5,
        "proton_gt10": 1 + np.sin(np.arange(300) / 13) ** 2,
        "proton_gt50": 0.5 + np.sin(np.arange(300) / 11) ** 2,
        "proton_gt100": 0.1 + np.sin(np.arange(300) / 9) ** 2,
    })
    flux_path = tmp_path / "flux.parquet"
    flux.to_parquet(flux_path, index=False)
    summary = build_stats_summary(
        metrics_path,
        flux_path,
        max_lag=2,
        block_size=3,
        n_resamples=20,
        n_permutations=20,
        random_state=11,
    )
    assert not summary.empty
    assert "circular_shift_p_value" in summary
    summary.to_csv(exports / "stats_summary.csv", index=False)

    figures = make_figures(
        exports,
        tmp_path / "figures",
        flux_path=flux_path,
        processed_root=processed,
    )
    assert len(figures) == 4
    assert all(path.stat().st_size > 1000 for path in figures)
    recovery = pd.read_csv(exports / "empirical_spike_recovery.csv")
    assert set(recovery["band"]) == {"C02", "C13"}
    assert set(recovery["morphology"]) == {"single_pixel", "two_by_two"}
    assert recovery["injection_trials"].gt(0).all()
    assert recovery["baseline_fpr_scan_mean_ppm"].notna().all()

    # Clean-checkout fallback: generate all 4 figures without baseline NetCDFs
    # while leaving the tracked empirical recovery CSV untouched.
    saved_recovery_bytes = (exports / "empirical_spike_recovery.csv").read_bytes()
    clean_figs_dir = tmp_path / "clean_figures"
    clean_figures = make_figures(
        exports,
        clean_figs_dir,
        flux_path=flux_path,
        processed_root=tmp_path / "empty_processed",
    )
    assert len(clean_figures) == 4
    assert all(path.stat().st_size > 1000 for path in clean_figures)
    assert (exports / "empirical_spike_recovery.csv").read_bytes() == saved_recovery_bytes
