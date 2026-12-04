"""Offline tests for cross-validation loading and batch audit reporting."""

import csv
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from scripts.run_batch_audit import collect_audit_rows, render_markdown_report
from src.ingestion.crossval_loader import (
    MANIFEST_FIELDS,
    build_summary_rows,
    solar_zenith_angle,
)


def _write_scan(path: Path, *, include_dqf: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    variables = {"Rad": (("y", "x"), np.array([[1.0, 2.0], [np.nan, 4.0]], dtype=np.float32))}
    if include_dqf:
        variables["DQF"] = (("y", "x"), np.array([[0, 0], [1, -1]], dtype=np.float32))
    xr.Dataset(variables).to_netcdf(path, engine="h5netcdf")


def _write_manifest(path: Path, refs: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "scan_time_utc": "2024-05-10T18:00:20.700Z",
        "g16_c13_file": refs["g16_c13"],
        "g18_c13_file": refs["g18_c13"],
        "g16_c02_file": refs["g16_c02"],
        "g18_c02_file": refs["g18_c02"],
        "time_offset_sec": "1.600",
    }
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerow(row)


def _synthetic_crossval(tmp_path: Path, *, omit_dqf: bool = False):
    event_root = tmp_path / "processed" / "event_1"
    refs = {}
    for satellite in ("G16", "G18"):
        for band in ("C13", "C02"):
            key = f"{satellite.lower()}_{band.lower()}"
            reference = f"{satellite}/{band}/scan.nc"
            _write_scan(
                event_root / reference,
                include_dqf=not (omit_dqf and satellite == "G18" and band == "C02"),
            )
            refs[key] = reference
    manifest = tmp_path / "exports" / "alignment.csv"
    _write_manifest(manifest, refs)
    return event_root, manifest


def test_crossval_summary_validates_files_and_reports_qc_metrics(tmp_path):
    event_root, manifest = _synthetic_crossval(tmp_path)

    rows = build_summary_rows(
        "event_1",
        manifest,
        tmp_path / "processed",
        {"lat_min": -5, "lat_max": 5, "lon_min": -95, "lon_max": -85},
    )

    assert len(rows) == 1
    assert rows[0]["g16_c13_finite_pixel_count"] == 3
    assert rows[0]["g16_c13_dqf0_fraction"] == "0.5"
    assert rows[0]["g16_c13_rad_median"] == "2"
    assert rows[0]["roi_center_is_daylight"] is True
    assert (event_root / "G18/C02/scan.nc").is_file()


def test_crossval_summary_rejects_missing_required_variable(tmp_path):
    _, manifest = _synthetic_crossval(tmp_path, omit_dqf=True)

    with pytest.raises(ValueError, match="Missing required variable"):
        build_summary_rows("event_1", manifest, tmp_path / "processed")


def test_crossval_summary_rejects_invalid_manifest_schema(tmp_path):
    manifest = tmp_path / "alignment.csv"
    manifest.write_text("scan_time_utc,g16_c13_file\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing required columns"):
        build_summary_rows("event_1", manifest, tmp_path / "processed")


def test_crossval_summary_rejects_path_outside_expected_satellite_band(tmp_path):
    _, manifest = _synthetic_crossval(tmp_path)
    text = manifest.read_text(encoding="utf-8").replace("G18/C02/scan.nc", "../secret.nc")
    manifest.write_text(text, encoding="utf-8")

    with pytest.raises(ValueError, match="stay inside"):
        build_summary_rows("event_1", manifest, tmp_path / "processed")


def test_batch_audit_counts_slots_and_renders_checkpoint_summary(tmp_path):
    processed = tmp_path / "processed"
    raw = tmp_path / "raw_tmp"
    scan_name = "OR_ABI-L1b-RadF-M6C13_G16_s20241311800207_e20241311809526_c20241311809570.nc"
    scan_path = processed / "event_1" / "G16" / "C13" / scan_name
    scan_path.parent.mkdir(parents=True)
    scan_path.touch()
    config = {
        "events": {
            "event_1": {"start": "2024-05-10T18:00:00Z", "end": "2024-05-10T18:20:00Z"},
            "event_2": {"start": None, "end": None},
        },
        "goes": {
            "roi_lat_lon": {
                "lat_min": -5,
                "lat_max": 5,
                "lon_min": -110,
                "lon_max": -100,
            }
        },
    }

    rows = collect_audit_rows(
        config,
        processed_root=processed,
        raw_dir=raw,
        ingestion_errors={"event_1": ["noaa-goes16: downloader exited with status 2"]},
    )
    event_row = next(row for row in rows if row["event"] == "event_1")
    alignment = tmp_path / "alignment.csv"
    with alignment.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=("time_offset_sec",))
        writer.writeheader()
        writer.writerows({"time_offset_sec": "1.600"} for _ in range(144))
    report = render_markdown_report(
        rows,
        config=config,
        include_g18=False,
        processed_total_bytes=scan_path.stat().st_size,
        raw_tmp_nc_count=0,
        alignment_manifest=alignment,
    )
    assert event_row["expected_scans_per_band"] == 2
    assert event_row["c13_actual_scans"] == 1
    assert event_row["c13_missing_cadences"] == 1
    assert next(row for row in rows if row["event"] == "event_2")["status"] == "waiting_for_timestamps"
    assert "GeneralLicense/NRTLicense HTTP 403" in report
    assert "144/144 aligned pairs" in report
    assert "2024-05-10T18:10:00Z" in report
    assert "current `config/config.yaml` ROI is [-5, 5]° latitude" in report
    assert "[-110, -100]° longitude" in report
    assert "## Ingestion errors" in report
    assert "noaa-goes16: downloader exited with status 2" in report


def test_solar_zenith_is_finite_for_utc_timestamp():
    angle = solar_zenith_angle(datetime(2024, 5, 10, 18, tzinfo=timezone.utc), 0.0, -90.0)

    assert 0.0 <= angle <= 180.0
