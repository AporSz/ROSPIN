"""Validate aligned GOES scans and export per-scan cross-validation diagnostics."""

from __future__ import annotations

import argparse
import csv
import math
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

import numpy as np
import xarray as xr
import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXPORTS = PROJECT_ROOT / "data" / "exports"
MANIFEST_FIELDS = (
    "scan_time_utc",
    "g16_c13_file",
    "g18_c13_file",
    "g16_c02_file",
    "g18_c02_file",
    "time_offset_sec",
)
SUMMARY_FIELDS = (
    "event",
    "scan_time_utc",
    "time_offset_sec",
    "roi_center_solar_zenith_deg",
    "roi_center_is_daylight",
    *(
        f"{satellite}_{band}_{metric}"
        for satellite in ("g16", "g18")
        for band in ("c13", "c02")
        for metric in (
            "finite_pixel_count",
            "dqf0_fraction",
            "rad_median",
            "rad_std",
        )
    ),
)
SCAN_FILES = {
    ("g16", "c13"): "g16_c13_file",
    ("g18", "c13"): "g18_c13_file",
    ("g16", "c02"): "g16_c02_file",
    ("g18", "c02"): "g18_c02_file",
}


def parse_utc_timestamp(value: str, label: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty ISO-8601 timestamp")
    try:
        timestamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{label} is not a valid ISO-8601 timestamp") from exc
    if timestamp.tzinfo is None:
        raise ValueError(f"{label} must include a timezone")
    return timestamp.astimezone(timezone.utc)


def load_config(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    if not isinstance(config, dict):
        raise ValueError(f"Configuration at {path} must contain a YAML mapping")
    return config


def _validate_manifest_fields(fieldnames: list[str] | None) -> None:
    missing = [field for field in MANIFEST_FIELDS if field not in (fieldnames or [])]
    if missing:
        raise ValueError(
            "Alignment manifest is missing required columns: " + ", ".join(missing)
        )


def _resolve_scan_path(
    event_root: Path,
    reference: str,
    *,
    satellite: str,
    band: str,
) -> Path:
    relative = PurePosixPath(reference)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"Manifest path must stay inside the event directory: {reference!r}")
    expected_prefix = (satellite.upper(), band.upper())
    if relative.parts[:2] != expected_prefix:
        raise ValueError(
            f"Manifest entry {reference!r} must be under "
            f"{expected_prefix[0]}/{expected_prefix[1]}"
        )
    path = event_root.joinpath(*relative.parts)
    if not path.is_file():
        raise FileNotFoundError(f"Manifest references missing scan file: {path}")
    return path


def _scan_diagnostics(path: Path) -> dict[str, int | float]:
    try:
        with xr.open_dataset(path, engine="h5netcdf") as dataset:
            missing = [name for name in ("Rad", "DQF") if name not in dataset]
            if missing:
                raise ValueError(
                    f"Missing required variable(s): {', '.join(missing)}"
                )
            radiance = dataset["Rad"]
            quality = dataset["DQF"]
            if radiance.ndim != 2 or quality.dims != radiance.dims:
                raise ValueError("Rad and DQF must share the same 2-D dimensions")
            if not np.issubdtype(radiance.dtype, np.number):
                raise ValueError("Rad must have a numeric dtype")
            if not np.issubdtype(quality.dtype, np.number):
                raise ValueError("DQF must have a numeric dtype")
            rad = np.asarray(radiance.values, dtype=np.float64)
            dqf = np.asarray(quality.values)
    except (OSError, ValueError, KeyError) as exc:
        raise ValueError(f"Could not validate GOES scan {path}: {exc}") from exc

    finite_rad = np.isfinite(rad)
    finite_dqf = np.isfinite(dqf)
    valid_rad = rad[finite_rad]
    return {
        "finite_pixel_count": int(finite_rad.sum()),
        "dqf0_fraction": (
            float(np.count_nonzero(dqf[finite_dqf] == 0) / finite_dqf.sum())
            if finite_dqf.any()
            else math.nan
        ),
        "rad_median": float(np.median(valid_rad)) if valid_rad.size else math.nan,
        "rad_std": float(np.std(valid_rad)) if valid_rad.size else math.nan,
    }


def solar_zenith_angle(timestamp: datetime, latitude: float, longitude: float) -> float:
    """Approximate solar zenith from UTC, using the NOAA fractional-year equations."""
    utc = timestamp.astimezone(timezone.utc)
    day_fraction = (
        utc.hour + utc.minute / 60 + utc.second / 3600 + utc.microsecond / 3.6e9
    )
    year_length = 366 if _is_leap_year(utc.year) else 365
    gamma = 2 * math.pi / year_length * (utc.timetuple().tm_yday - 1 + (day_fraction - 12) / 24)
    equation_of_time = 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma)
        - 0.040849 * math.sin(2 * gamma)
    )
    declination = (
        0.006918
        - 0.399912 * math.cos(gamma)
        + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma)
        + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma)
        + 0.00148 * math.sin(3 * gamma)
    )
    true_solar_minutes = day_fraction * 60 + equation_of_time + 4 * longitude
    hour_angle = math.radians(true_solar_minutes / 4 - 180)
    latitude_radians = math.radians(latitude)
    cosine_zenith = (
        math.sin(latitude_radians) * math.sin(declination)
        + math.cos(latitude_radians) * math.cos(declination) * math.cos(hour_angle)
    )
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine_zenith))))


def _is_leap_year(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _format_metric(value: Any) -> str | int:
    if isinstance(value, (float, np.floating)):
        return "" if not math.isfinite(float(value)) else f"{float(value):.8g}"
    return value


def build_summary_rows(
    event: str,
    manifest_path: str | Path,
    processed_root: str | Path,
    roi_lat_lon: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    manifest = Path(manifest_path)
    event_root = Path(processed_root) / event
    with manifest.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        _validate_manifest_fields(reader.fieldnames)
        alignments = list(reader)
    if not alignments:
        raise ValueError(f"Alignment manifest contains no scan pairs: {manifest}")

    latitude = longitude = None
    if roi_lat_lon is not None:
        try:
            latitude = (float(roi_lat_lon["lat_min"]) + float(roi_lat_lon["lat_max"])) / 2
            longitude = (float(roi_lat_lon["lon_min"]) + float(roi_lat_lon["lon_max"])) / 2
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Configured ROI must contain numeric latitude/longitude bounds") from exc

    rows: list[dict[str, Any]] = []
    for alignment in alignments:
        timestamp = parse_utc_timestamp(alignment["scan_time_utc"], "scan_time_utc")
        row: dict[str, Any] = {
            "event": event,
            "scan_time_utc": timestamp.isoformat(timespec="milliseconds").replace(
                "+00:00", "Z"
            ),
            "time_offset_sec": alignment["time_offset_sec"],
            "roi_center_solar_zenith_deg": "",
            "roi_center_is_daylight": "",
        }
        if latitude is not None and longitude is not None:
            zenith = solar_zenith_angle(timestamp, latitude, longitude)
            row["roi_center_solar_zenith_deg"] = f"{zenith:.3f}"
            row["roi_center_is_daylight"] = zenith < 90

        for (satellite, band), field in SCAN_FILES.items():
            path = _resolve_scan_path(
                event_root,
                alignment.get(field, ""),
                satellite=satellite,
                band=band,
            )
            diagnostics = _scan_diagnostics(path)
            prefix = f"{satellite}_{band}"
            for metric, value in diagnostics.items():
                row[f"{prefix}_{metric}"] = _format_metric(value)
        rows.append(row)
    return rows


def write_summary(
    event: str,
    manifest_path: str | Path,
    processed_root: str | Path,
    output_path: str | Path,
    roi_lat_lon: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    rows = build_summary_rows(event, manifest_path, processed_root, roi_lat_lon)
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Validated {len(rows)} aligned scan pair(s)")
    print(f"QC summary written: {destination}")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate aligned GOES scans and export per-scan QC diagnostics."
    )
    parser.add_argument("--event", required=True, help="Event name used in the alignment manifest")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--processed-root", type=Path, default=PROJECT_ROOT / "data" / "processed")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--config", type=Path, default=PROJECT_ROOT / "config" / "config.yaml")
    args = parser.parse_args(argv)
    manifest = args.manifest or DEFAULT_EXPORTS / f"{args.event}_g16_g18_alignment.csv"
    output = args.output or DEFAULT_EXPORTS / f"{args.event}_g16_g18_qc_summary.csv"
    try:
        config = load_config(args.config)
        roi = config.get("goes", {}).get("roi_lat_lon")
        write_summary(args.event, manifest, args.processed_root, output, roi)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
