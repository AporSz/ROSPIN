"""Offline unit tests for nightside C02 fixed-pattern ADC de-striping."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from src.analysis.metrics import (
    compute_outlier_mask,
    compute_scan_metrics,
    destripe_dark_frame,
    process_abi_dataset,
)
from src.visualization.make_destripe_figure import main as destripe_fig_main


def test_destripe_removes_column_and_row_bias_and_improves_weak_spike_recovery():
    rng = np.random.default_rng(101)
    ny, nx = 160, 160
    base_noise = rng.normal(0.0, 0.4, size=(ny, nx))
    col_stripes = rng.normal(0.0, 0.9, size=(1, nx))
    row_stripes = rng.normal(0.0, 0.5, size=(ny, 1))
    rad = (base_noise + col_stripes + row_stripes).astype(np.float32)
    dqf = np.zeros((ny, nx), dtype=np.int8)

    # Inject 20 moderate (+3.2) spikes that are buried by the strong striping
    coords = [(20 + i * 6, 20 + ((i * 11) % 120)) for i in range(20)]
    for y, x in coords:
        rad[y, x] += 3.2

    raw_mask, raw_mad = compute_outlier_mask(rad, dqf, destripe=False)
    clean_mask, clean_mad = compute_outlier_mask(rad, dqf, destripe=True)

    assert clean_mad < raw_mad * 0.7
    raw_recovered = sum(bool(raw_mask[y, x]) for y, x in coords)
    clean_recovered = sum(bool(clean_mask[y, x]) for y, x in coords)
    assert clean_recovered >= 18
    assert clean_recovered > raw_recovered


def test_destripe_is_immune_to_extreme_spikes_and_preserves_masked_pixels():
    rng = np.random.default_rng(7)
    rad = rng.normal(0.0, 0.4, size=(80, 80)).astype(np.float32)
    dqf = np.zeros((80, 80), dtype=np.float32)
    dqf[:5, :] = -1.0
    rad[:5, :] = np.nan
    dqf[5, :] = 2.0
    rad[5, :] = 9999.0

    # Inject a huge +40 sigma single-pixel spike
    rad[40, 40] += 16.0

    cleaned = destripe_dark_frame(rad, dqf)
    assert np.all(np.isnan(cleaned[:5, :]))
    assert np.all(cleaned[5, :] == 9999.0)

    metrics = compute_scan_metrics(rad, dqf, destripe=True)
    assert metrics["outlier_count_5sig"] == 1
    assert metrics["single_pixel_count"] == 1


def test_process_abi_dataset_applies_destripe_only_to_nightside_c02():
    rng = np.random.default_rng(19)
    ny, nx = 60, 60
    stripes = rng.normal(0.0, 1.0, size=(1, nx))
    night = (rng.normal(0.0, 0.3, size=(ny, nx)) + stripes).astype(np.float32)
    day = (rng.normal(80.0, 15.0, size=(ny, nx)) + stripes).astype(np.float32)
    times = pd.to_datetime(["2024-05-11T06:00:00Z", "2024-05-11T18:00:00Z"])
    ds = xr.Dataset(
        {
            "Rad": (("time", "y", "x"), np.stack([night, day], axis=0)),
            "DQF": (("time", "y", "x"), np.zeros((2, ny, nx), dtype=np.int8)),
        },
        coords={"time": times.tz_localize(None)},
    )
    roi = {"lat_min": -5.0, "lat_max": 5.0, "lon_min": -110.0, "lon_max": -100.0}
    raw_df = process_abi_dataset(ds, "G16", "C02", roi_lat_lon=roi, destripe_c02=False)
    clean_df = process_abi_dataset(ds, "G16", "C02", roi_lat_lon=roi, destripe_c02=True)

    assert clean_df.loc[0, "bg_noise_mad"] < raw_df.loc[0, "bg_noise_mad"] * 0.6
    # Daytime scan must be untouched
    assert clean_df.loc[1, "bg_noise_mad"] == raw_df.loc[1, "bg_noise_mad"]


def test_make_destripe_figure_cli_renders_png(tmp_path):
    rng = np.random.default_rng(5)
    for subdir, stamp, spike in (
        ("baseline", "2024-05-02T07:05:00Z", False),
        ("storm", "2024-05-11T06:05:00Z", True),
    ):
        rad = (rng.normal(0.0, 0.5, size=(120, 120)) + rng.normal(0.0, 0.3, size=(1, 120))).astype(np.float32)
        if spike:
            rad[60, 60] += 8.0
        ds = xr.Dataset(
            {
                "Rad": (("y", "x"), rad),
                "DQF": (("y", "x"), np.zeros((120, 120), dtype=np.float32)),
            },
            coords={
                "y": np.arange(120, dtype=np.float32),
                "x": np.arange(120, dtype=np.float32),
                "t": np.datetime64(pd.Timestamp(stamp).tz_convert("UTC").tz_localize(None)),
            },
            attrs={"roi_lat_min": -5.0, "roi_lat_max": 5.0, "roi_lon_min": -110.0, "roi_lon_max": -100.0},
        )
        folder = tmp_path / subdir
        folder.mkdir(parents=True)
        ds.to_netcdf(folder / "scan.nc", engine="h5netcdf")

    out = tmp_path / "figure_6_destripe_diagnostic.png"
    rc = destripe_fig_main([
        "--baseline-dir", str(tmp_path / "baseline"),
        "--storm-dir", str(tmp_path / "storm"),
        "--output", str(out),
        "--zoom-size", "60",
    ])
    assert rc == 0
    assert out.is_file()
    assert out.stat().st_size > 20_000
