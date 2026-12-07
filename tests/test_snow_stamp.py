"""Offline unit tests for src.visualization.make_snow_stamp using synthetic NetCDFs."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from src.analysis.metrics import compute_scan_metrics
from src.visualization.make_snow_stamp import (
    detect_positive_spikes,
    lookup_swpc_flux,
    main,
    make_snow_stamp,
    select_nightside_scan,
)


def _write_synthetic_c02_scan(
    path: Path,
    timestamp_utc: str,
    rad: np.ndarray,
    dqf: np.ndarray,
    *,
    roi: tuple[float, float, float, float] = (-5.0, 5.0, -110.0, -100.0),
) -> Path:
    ny, nx = rad.shape
    ds = xr.Dataset(
        data_vars={
            "Rad": (("y", "x"), rad.astype(np.float32)),
            "DQF": (("y", "x"), dqf.astype(np.float32)),
        },
        coords={
            "y": np.linspace(0.015, -0.015, ny, dtype=np.float32),
            "x": np.linspace(-0.098, -0.073, nx, dtype=np.float32),
            "t": np.datetime64(pd.Timestamp(timestamp_utc).tz_convert("UTC").tz_localize(None)),
        },
        attrs={
            "roi_lat_min": roi[0],
            "roi_lat_max": roi[1],
            "roi_lon_min": roi[2],
            "roi_lon_max": roi[3],
        },
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    ds.to_netcdf(path, engine="h5netcdf")
    return path


def test_detect_positive_spikes_matches_metrics_exactly():
    rng = np.random.default_rng(7)
    rad = rng.normal(0.01, 0.55, size=(120, 120)).astype(np.float32)
    dqf = np.zeros((120, 120), dtype=np.float32)

    # Off-disk corner (-1) and flagged row (DQF=2) with extreme radiance
    dqf[:10, :] = -1.0
    rad[:10, :] = np.nan
    dqf[10, :] = 2.0
    rad[10, :] = 9999.0

    # Inject 4 isolated +9 sigma single-pixel hits
    hits = [(40, 40), (60, 75), (85, 30), (95, 95)]
    for y, x in hits:
        rad[y, x] += 9.0 * 0.55

    det = detect_positive_spikes(rad, dqf)
    ref = compute_scan_metrics(rad, dqf)

    assert det["outlier_count_5sig"] == ref["outlier_count_5sig"]
    assert np.isclose(det["outlier_rate_ppm"], ref["outlier_rate_ppm"])
    assert np.isclose(det["mad_sigma"], ref["bg_noise_mad"])
    for y, x in hits:
        assert bool(det["spike_mask"][y, x]) is True
    assert not np.any(det["spike_mask"][:11, :])


def test_select_nightside_scan_filters_daytime_and_picks_storm_spikes(tmp_path):
    rng = np.random.default_rng(11)
    dqf = np.zeros((120, 120), dtype=np.float32)

    # Daytime scan (19:00 UTC at -105 deg lon is local solar noon -> SZA << 90)
    day_rad = rng.normal(85.0, 25.0, size=(120, 120)).astype(np.float32)
    day_rad[50, 50] += 500.0
    _write_synthetic_c02_scan(tmp_path / "day_1900.nc", "2024-05-11T19:00:00Z", day_rad, dqf)

    # Nightside scan with 0 spikes at 06:50 UTC
    night_clean = rng.normal(0.0, 0.55, size=(120, 120)).astype(np.float32)
    _write_synthetic_c02_scan(tmp_path / "night_0650.nc", "2024-05-11T06:50:00Z", night_clean, dqf)

    # Nightside scan with 3 injected proton hits at 07:05 UTC (near 07:00 UTC midnight)
    night_storm = rng.normal(0.0, 0.55, size=(120, 120)).astype(np.float32)
    for y, x in ((30, 30), (60, 60), (90, 90)):
        night_storm[y, x] += 10.0 * 0.55
    _write_synthetic_c02_scan(tmp_path / "night_0705.nc", "2024-05-11T07:05:00Z", night_storm, dqf)

    selected = select_nightside_scan(tmp_path, prefer_spikes=True)
    assert selected.path.name == "night_0705.nc"
    assert selected.solar_zenith_deg > 90.0
    assert selected.outlier_count_5sig >= 3


def test_make_snow_stamp_cli_generates_png_with_swpc_annotations(tmp_path):
    rng = np.random.default_rng(99)
    dqf = np.zeros((140, 140), dtype=np.float32)

    base_dir = tmp_path / "baseline"
    storm_dir = tmp_path / "storm"
    base_rad = rng.normal(0.01, 0.55, size=(140, 140)).astype(np.float32)
    storm_rad = rng.normal(0.01, 0.55, size=(140, 140)).astype(np.float32)
    # Inject a 2-pixel proton streak + 3 isolated hits
    storm_rad[70, 70] += 11.0 * 0.55
    storm_rad[70, 71] += 8.5 * 0.55
    for y, x in ((35, 45), (100, 90), (45, 110)):
        storm_rad[y, x] += 9.5 * 0.55

    _write_synthetic_c02_scan(base_dir / "base_0700.nc", "2024-05-02T07:00:00Z", base_rad, dqf)
    _write_synthetic_c02_scan(storm_dir / "storm_0705.nc", "2024-05-11T07:05:00Z", storm_rad, dqf)

    swpc_path = tmp_path / "goes16_swpc_flux.parquet"
    pd.DataFrame(
        {
            "time": pd.to_datetime(["2024-05-02T07:00:00Z", "2024-05-11T07:05:00Z"], utc=True),
            "xrsb_flux": [4.2e-6, 1.1e-4],
            "proton_gt10": [0.72, 185.4],
            "proton_gt50": [0.35, 14.2],
            "proton_gt100": [0.28, 6.4],
        }
    ).to_parquet(swpc_path, index=False)

    # Verify nearest SWPC lookup directly
    storm_flux = lookup_swpc_flux(swpc_path, pd.Timestamp("2024-05-11T07:06:00Z"))
    assert np.isclose(storm_flux["proton_gt10"], 185.4)
    assert np.isclose(storm_flux["proton_gt50"], 14.2)

    out_png = tmp_path / "figure_5_detector_snow_stamp.png"
    rc = main(
        [
            "--baseline-dir", str(base_dir),
            "--storm-dir", str(storm_dir),
            "--swpc-path", str(swpc_path),
            "--output", str(out_png),
            "--zoom-size", "60",
        ]
    )
    assert rc == 0
    assert out_png.is_file()
    assert out_png.stat().st_size > 20_000


def test_select_nightside_scan_raises_when_only_daytime_present(tmp_path):
    rng = np.random.default_rng(3)
    rad = rng.normal(70.0, 15.0, size=(60, 60)).astype(np.float32)
    dqf = np.zeros((60, 60), dtype=np.float32)
    _write_synthetic_c02_scan(tmp_path / "noon.nc", "2024-05-11T19:00:00Z", rad, dqf)

    with pytest.raises(ValueError, match="No nightside scans"):
        select_nightside_scan(tmp_path, prefer_spikes=False)
