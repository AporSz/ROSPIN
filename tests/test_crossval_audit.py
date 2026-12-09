"""Offline tests for cross-validation loading and batch audit reporting."""

import csv
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import xarray as xr
from pyproj import CRS, Transformer

import scripts.run_batch_audit as batch_audit
from scripts.run_batch_audit import collect_audit_rows, render_markdown_report
from src.ingestion.crossval_loader import (
    MANIFEST_FIELDS,
    build_summary_rows,
    solar_zenith_angle,
)
from src.ingestion.align_goes_crossval import compute_spatial_overlap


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
    assert rows[0]["g16_c13_finite_pixel_count"] == 2
    assert rows[0]["g16_c13_dqf0_fraction"] == "1"
    assert rows[0]["g16_c13_rad_median"] == "1.5"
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
        processed_root=processed,
        raw_dir=raw,
        alignment_manifest=alignment,
    )
    assert event_row["expected_scans_per_band"] == 2
    assert event_row["c13_actual_scans"] == 1
    assert event_row["c13_missing_cadences"] == 1
    assert next(row for row in rows if row["event"] == "event_2")["status"] == "waiting_for_timestamps"
    assert "GeneralLicense/NRTLicense HTTP 403" in report
    assert "144/144 aligned pairs" in report
    assert "2024-05-10T18:10:00Z" in report
    assert "configured ROI is [-5, 5]° latitude" in report
    assert "[-110, -100]° longitude" in report
    assert f"Total `{processed}/` footprint" in report
    assert f"directly in `{raw}/`" in report
    assert "## Ingestion errors" in report
    assert "noaa-goes16: downloader exited with status 2" in report

    repo_report = render_markdown_report(
        rows,
        config=config,
        include_g18=False,
        processed_total_bytes=0,
        raw_tmp_nc_count=0,
        processed_root=batch_audit.PROJECT_ROOT / "data" / "processed",
        raw_dir=batch_audit.PROJECT_ROOT / "data" / "raw_tmp",
        alignment_manifest=alignment,
    )
    assert "Total `data/processed/` footprint" in repo_report
    assert "directly in `data/raw_tmp/`" in repo_report


def test_batch_audit_passes_selected_roots_and_config_to_downloader(
    tmp_path, monkeypatch
):
    config = tmp_path / "config.yaml"
    config.write_text(
        "paths: {}\n"
        "goes:\n"
        "  buckets: [noaa-goes16, noaa-goes18]\n"
        "events:\n"
        "  event_1:\n"
        '    start: "2024-05-10T18:00:00Z"\n'
        '    end: "2024-05-10T18:10:00Z"\n',
        encoding="utf-8",
    )
    processed = tmp_path / "corrected"
    raw = tmp_path / "raw"
    exports = tmp_path / "exports"
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(batch_audit.subprocess, "run", fake_run)
    monkeypatch.setattr(batch_audit, "collect_audit_rows", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        batch_audit, "render_markdown_report", lambda *args, **kwargs: "report"
    )

    assert batch_audit.main([
        "--include-g18",
        "--config", str(config),
        "--processed-root", str(processed),
        "--raw-dir", str(raw),
        "--exports-dir", str(exports),
    ]) == 0

    assert len(commands) == 2
    for command in commands:
        assert command[command.index("--config") + 1] == str(config)
        assert command[command.index("--processed-root") + 1] == str(processed)
        assert command[command.index("--raw-dir") + 1] == str(raw)


def test_solar_zenith_is_finite_for_utc_timestamp():
    angle = solar_zenith_angle(datetime(2024, 5, 10, 18, tzinfo=timezone.utc), 0.0, -90.0)

    assert 0.0 <= angle <= 180.0


def _projected_equatorial_grid(longitude_origin: float):
    height = 35_786_023.0
    projection = {
        "perspective_point_height": height,
        "semi_major_axis": 6_378_137.0,
        "semi_minor_axis": 6_356_752.31414,
        "longitude_of_projection_origin": longitude_origin,
    }
    crs = CRS.from_proj4(
        f"+proj=geos +h={height} +lon_0={longitude_origin} +sweep=x "
        f"+a={projection['semi_major_axis']} +b={projection['semi_minor_axis']} "
        "+units=m +no_defs"
    )
    transformer = Transformer.from_crs(CRS.from_epsg(4326), crs, always_xy=True)
    longitudes = np.linspace(-109.975, -100.025, 200)
    x_m, _ = transformer.transform(longitudes, np.zeros_like(longitudes))
    return projection, np.asarray(x_m / height), np.array([0.0]), longitudes


def test_spatial_overlap_detects_independent_and_coincident_geographic_hits():
    g16_projection, g16_x, g16_y, longitudes = _projected_equatorial_grid(-75.0)
    g18_projection, g18_x, g18_y, _ = _projected_equatorial_grid(-137.0)
    g16_mask = np.zeros((1, len(g16_x)), dtype=bool)
    g18_mask = np.zeros((1, len(g18_x)), dtype=bool)
    g16_mask[0, np.argmin(np.abs(longitudes - -108.0))] = True
    g18_mask[0, np.argmin(np.abs(longitudes - -108.0))] = True

    coincident = compute_spatial_overlap(
        g16_mask, g16_x, g16_y, g16_projection,
        g18_mask, g18_x, g18_y, g18_projection,
    )
    assert coincident["spatial_jaccard"] == 1.0
    assert coincident["coincident_cell_fraction"] == 1.0
    assert coincident["roi_support_overlap_fraction"] > 0.99

    g18_independent_mask = np.zeros_like(g18_mask)
    g18_independent_mask[0, np.argmin(np.abs(longitudes - -101.0))] = True
    independent = compute_spatial_overlap(
        g16_mask, g16_x, g16_y, g16_projection,
        g18_independent_mask, g18_x, g18_y, g18_projection,
    )
    assert independent["spatial_jaccard"] == 0.0
    assert independent["coincident_cell_fraction"] == 0.0

    disjoint = compute_spatial_overlap(
        np.ones((1, 1), dtype=bool),
        g16_x[[np.argmin(np.abs(longitudes + 108.0))]],
        g16_y,
        g16_projection,
        np.ones((1, 1), dtype=bool),
        g18_x[[np.argmin(np.abs(longitudes + 101.0))]],
        g18_y,
        g18_projection,
    )
    assert disjoint["roi_support_overlap_fraction"] == 0.0
    assert np.isnan(disjoint["spatial_jaccard"])
