"""Run configured GOES ingestion jobs and export a checkpoint-ready audit."""

from __future__ import annotations

import argparse
import csv
import math
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import yaml
import xarray as xr

from src.ingestion.goes_downloader import parse_utc_timestamp, scan_start_time


CADENCE = timedelta(minutes=10)
AUDIT_FIELDS = (
    "event",
    "satellite",
    "start_utc",
    "end_utc",
    "expected_scans_per_band",
    "c13_actual_scans",
    "c13_missing_cadences",
    "c13_missing_times_utc",
    "c02_actual_scans",
    "c02_missing_cadences",
    "c02_missing_times_utc",
    "event_processed_bytes",
    "processed_total_bytes",
    "raw_tmp_nc_count",
    "config_roi",
    "data_roi",
    "roi_match_config",
    "status",
    "ingestion_error",
)


def _resolve_path(root: Path, configured: str, fallback: str) -> Path:
    candidate = Path(configured if configured else fallback)
    return candidate if candidate.is_absolute() else root / candidate


def _parse_window(event: dict[str, Any], name: str) -> tuple[datetime, datetime] | None:
    start_value = event.get("start")
    end_value = event.get("end")
    if start_value is None or end_value is None:
        return None
    start = parse_utc_timestamp(start_value, f"events.{name}.start")
    end = parse_utc_timestamp(end_value, f"events.{name}.end")
    if end <= start:
        raise ValueError(f"events.{name}.end must be later than start")
    return start, end


def _expected_count(start: datetime, end: datetime) -> int:
    duration = (end - start).total_seconds()
    return math.ceil(duration / CADENCE.total_seconds())


def _scan_slot_counts(
    directory: Path, start: datetime, end: datetime
) -> tuple[int, list[str]]:
    expected = _expected_count(start, end)
    matched_slots: set[int] = set()
    if directory.is_dir():
        for path in directory.glob("*.nc"):
            scan_time = scan_start_time(path.name)
            if not start <= scan_time < end:
                continue
            offset = (scan_time - start).total_seconds()
            slot = round(offset / CADENCE.total_seconds())
            if 0 <= slot < expected and abs(offset - slot * CADENCE.total_seconds()) <= 120:
                matched_slots.add(slot)
    missing = [
        (start + index * CADENCE).strftime("%Y-%m-%dT%H:%M:%SZ")
        for index in range(expected)
        if index not in matched_slots
    ]
    return len(matched_slots), missing


def _directory_size(path: Path) -> int:
    return sum(file.stat().st_size for file in path.rglob("*") if file.is_file())


def _event_names(config: dict[str, Any]) -> tuple[str, ...]:
    events = config.get("events", {})
    if not isinstance(events, dict):
        raise ValueError("Configuration events section must be a mapping")
    return tuple(name for name, value in events.items() if isinstance(value, dict))


def _roi_summary(event_root: Path, satellite: str) -> tuple[str, bool | None]:
    roi_attrs = ("roi_lat_min", "roi_lat_max", "roi_lon_min", "roi_lon_max")
    band_values: list[tuple[float, ...]] = []
    for band in ("C13", "C02"):
        files = sorted((event_root / satellite / band).glob("*.nc"))
        if not files:
            continue
        try:
            with xr.open_dataset(files[0], engine="h5netcdf") as dataset:
                band_values.append(tuple(float(dataset.attrs[key]) for key in roi_attrs))
        except (OSError, KeyError, TypeError, ValueError):
            return "unavailable", False
    if not band_values:
        return "unavailable", None
    unique = set(band_values)
    text = ";".join(
        ",".join(f"{coordinate:g}" for coordinate in value)
        for value in sorted(unique)
    )
    return text, len(unique) == 1


def collect_audit_rows(
    config: dict[str, Any],
    *,
    processed_root: Path,
    raw_dir: Path,
    include_g18: bool = False,
    ingestion_errors: dict[str, list[str]] | None = None,
) -> list[dict[str, Any]]:
    events = config.get("events", {})
    if not isinstance(events, dict):
        raise ValueError("Configuration events section must be a mapping")
    rows: list[dict[str, Any]] = []
    raw_count = len(list(raw_dir.glob("*.nc"))) if raw_dir.exists() else 0
    processed_total = _directory_size(processed_root)
    ingestion_errors = ingestion_errors or {}

    config_roi = config.get("goes", {}).get("roi_lat_lon", {})
    config_roi_values = (
        tuple(float(config_roi[key]) for key in ("lat_min", "lat_max", "lon_min", "lon_max"))
        if isinstance(config_roi, dict)
        and all(key in config_roi for key in ("lat_min", "lat_max", "lon_min", "lon_max"))
        else None
    )
    config_roi_text = (
        ",".join(f"{value:g}" for value in config_roi_values)
        if config_roi_values else ""
    )
    for event_name in _event_names(config):
        event = events.get(event_name)
        if not isinstance(event, dict):
            event = {}
        window = _parse_window(event, event_name)
        event_root = processed_root / event_name
        event_size = _directory_size(event_root)
        if window is None:
            rows.append(
                {
                    "event": event_name,
                    "satellite": "",
                    "start_utc": event.get("start") or "",
                    "end_utc": event.get("end") or "",
                    "expected_scans_per_band": "",
                    "c13_actual_scans": "",
                    "c13_missing_cadences": "",
                    "c13_missing_times_utc": "",
                    "c02_actual_scans": "",
                    "c02_missing_cadences": "",
                    "c02_missing_times_utc": "",
                    "event_processed_bytes": event_size,
                    "processed_total_bytes": processed_total,
                    "raw_tmp_nc_count": raw_count,
                    "config_roi": "",
                    "data_roi": "",
                    "roi_match_config": "",
                    "status": "waiting_for_timestamps",
                    "ingestion_error": "; ".join(ingestion_errors.get(event_name, [])),
                }
            )
            continue

        start, end = window
        satellites = ["G16"]
        g18_dir = event_root / "G18"
        if include_g18 or (g18_dir.is_dir() and any(g18_dir.rglob("*.nc"))):
            satellites.append("G18")
        for satellite in satellites:
            c13_count, c13_missing = _scan_slot_counts(
                event_root / satellite / "C13", start, end
            )
            c02_count, c02_missing = _scan_slot_counts(
                event_root / satellite / "C02", start, end
            )
            rows.append(
                {
                    "event": event_name,
                    "satellite": satellite,
                    "start_utc": start.isoformat().replace("+00:00", "Z"),
                    "end_utc": end.isoformat().replace("+00:00", "Z"),
                    "expected_scans_per_band": _expected_count(start, end),
                    "c13_actual_scans": c13_count,
                    "c13_missing_cadences": len(c13_missing),
                    "c13_missing_times_utc": ";".join(c13_missing),
                    "c02_actual_scans": c02_count,
                    "c02_missing_cadences": len(c02_missing),
                    "c02_missing_times_utc": ";".join(c02_missing),
                    "event_processed_bytes": event_size,
                    "processed_total_bytes": processed_total,
                    "raw_tmp_nc_count": raw_count,
                    "config_roi": config_roi_text,
                    "data_roi": "",
                    "roi_match_config": "",
                    "status": "complete" if not c13_missing and not c02_missing else "incomplete",
                    "ingestion_error": "; ".join(ingestion_errors.get(event_name, [])),
                }
            )
            data_roi, bands_agree = _roi_summary(event_root, satellite)
            rows[-1]["data_roi"] = data_roi
            if bands_agree is not None and config_roi_values is not None:
                roi_matches = (
                    bands_agree
                    and data_roi == ",".join(f"{value:g}" for value in config_roi_values)
                )
                rows[-1]["roi_match_config"] = str(roi_matches).lower()
    return rows


def render_markdown_report(
    rows: list[dict[str, Any]],
    *,
    config: dict[str, Any],
    include_g18: bool,
    processed_total_bytes: int,
    raw_tmp_nc_count: int,
    processed_root: Path,
    raw_dir: Path,
    alignment_manifest: Path,
) -> str:
    by_event: dict[str, dict[str, dict[str, Any]]] = {}
    for row in rows:
        if row["satellite"]:
            by_event.setdefault(row["event"], {})[row["satellite"]] = row
    lines = [
        "# Checkpoint 2 Ingestion Summary",
        "",
        "## Multi-event GOES ingestion audit",
        "",
        "| Event | UTC window | Expected / band | G16 C13 / C02 | G16 missing C13 / C02 | G18 C13 / C02 | G18 missing C13 / C02 | Processed footprint | Status |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for event_name in _event_names(config):
        event_cfg = config.get("events", {}).get(event_name, {}) or {}
        g16 = by_event.get(event_name, {}).get("G16")
        g18 = by_event.get(event_name, {}).get("G18")
        if not event_cfg.get("start") or not event_cfg.get("end"):
            window_text = "timestamps pending"
            expected = "—"
            g16_actual = g16_missing = g18_actual = g18_missing = "—"
            size_text = "0 B"
            status = "waiting for timestamps"
        else:
            window_text = (
                f"{event_cfg['start']} – {event_cfg['end']}"
                .replace("T", " ")
                .replace("Z", " UTC")
            )
            expected = str(_expected_count(
                parse_utc_timestamp(event_cfg["start"], f"{event_name}.start"),
                parse_utc_timestamp(event_cfg["end"], f"{event_name}.end"),
            ))
            g16_actual = _band_counts(g16)
            g16_missing = _band_missing(g16)
            g18_actual = (
                _band_counts(g18)
                if g18
                else ("not requested" if not include_g18 else "0 / 0")
            )
            g18_missing = (
                _band_missing(g18)
                if g18
                else ("—" if not include_g18 else f"{expected} / {expected}")
            )
            size_text = _format_size(int(g16["event_processed_bytes"])) if g16 else "0 B"
            status = "complete" if g16 and g16["status"] == "complete" else "incomplete"
            if g18 and g18["status"] != "complete":
                status += "; G18 incomplete"
            if g16 and g16.get("ingestion_error"):
                status += "; ingestion error"
        lines.append(
            f"| {event_name} | {window_text} | {expected} | {g16_actual} | "
            f"{g16_missing} | {g18_actual} | {g18_missing} | {size_text} | {status} |"
        )

    missing_rows = [
        row
        for row in rows
        if row.get("c13_missing_times_utc") or row.get("c02_missing_times_utc")
    ]
    if missing_rows:
        lines.extend(["", "## Missing cadence timestamps", ""])
        for row in missing_rows:
            for band in ("c13", "c02"):
                timestamps = row.get(f"{band}_missing_times_utc")
                if timestamps:
                    lines.append(
                        f"- **{row['event']} {row['satellite']} {band.upper()}**: "
                        + ", ".join(timestamps.split(";"))
                    )

    configured_roi = config.get("goes", {}).get("roi_lat_lon", {})
    roi_text = (
        f"[{configured_roi.get('lat_min')}, {configured_roi.get('lat_max')}]° "
        f"latitude × [{configured_roi.get('lon_min')}, {configured_roi.get('lon_max')}]° longitude"
    )
    alignment_max = (
        _alignment_max_offset(alignment_manifest)
        if alignment_manifest.is_file()
        else None
    )
    lines.extend(
        [
            "",
            "## Trigger C pivot for Checkpoint 2",
            "",
            "EUMETSAT `EO:EUM:DAT:MSG:HRSEVIRI` access was blocked by the "
            "GeneralLicense/NRTLicense HTTP 403 response. Per Trigger C, the "
            "project stopped EUMETSAT API ingestion and pivoted cross-validation "
            "to GOES-16 versus GOES-18. "
            + (
                f"The event_1 manifest contains 144/144 aligned pairs with a maximum "
                f"absolute scan-time offset of {alignment_max:.1f}s."
                if alignment_max is not None
                else "No event_1 alignment manifest was found."
            ),
            "",
            f"The configured ROI is {roi_text}. Each event's stored ROI and "
            "whether its band products agree with the configuration are recorded "
            "in `ingestion_audit.csv`; historical products are not silently "
            "treated as matching the configured ROI.",
            "",
            "## Storage and temporary-file audit",
            "",
            f"- Total `{_display_path(processed_root)}/` footprint: {_format_size(processed_total_bytes)} "
            f"({processed_total_bytes:,} bytes).",
            f"- `.nc` files remaining directly in `{_display_path(raw_dir)}/`: **{raw_tmp_nc_count}**.",
            f"- G18 ingestion included in this run: **{'yes' if include_g18 else 'no (existing data audited where present)'}**.",
            "",
            "The machine-readable per-event/satellite counts and missing cadence "
            "timestamps are in `ingestion_audit.csv`.",
            "",
        ]
    )
    errors = {
        row["event"]: row["ingestion_error"]
        for row in rows
        if row.get("ingestion_error")
    }
    if errors:
        lines.extend(["", "## Ingestion errors", ""])
        lines.extend(f"- **{event}**: {detail}" for event, detail in errors.items())
        lines.append("")
    return "\n".join(lines)


def _band_counts(row: dict[str, Any] | None) -> str:
    return f"{row['c13_actual_scans']} / {row['c02_actual_scans']}" if row else "0 / 0"


def _band_missing(row: dict[str, Any] | None) -> str:
    return f"{row['c13_missing_cadences']} / {row['c02_missing_cadences']}" if row else "—"


def _display_path(path: Path) -> str:
    # Absolutize lexically without Path.resolve(): resolving would follow the
    # data/processed and data/raw_tmp symlinks out to /mnt/drive2/..., which is
    # outside PROJECT_ROOT, so relative_to() would raise and the display would
    # leak the mount path instead of the repo-relative "data/processed".
    absolute = path if path.is_absolute() else (PROJECT_ROOT / path)
    try:
        return absolute.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path)


def _format_size(byte_count: int) -> str:
    size = float(byte_count)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} TiB"


def _alignment_max_offset(manifest: Path) -> float:
    if not manifest.is_file():
        raise FileNotFoundError(f"Missing event_1 alignment manifest: {manifest}")
    with manifest.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if "time_offset_sec" not in (reader.fieldnames or []):
            raise ValueError(f"Alignment manifest is missing time_offset_sec: {manifest}")
        offsets = [abs(float(row["time_offset_sec"])) for row in reader]
    if len(offsets) != 144:
        raise ValueError(
            f"Expected 144 aligned event_1 pairs in {manifest}, found {len(offsets)}"
        )
    return max(offsets)


def _write_audit(rows: list[dict[str, Any]], csv_path: Path, markdown: str, md_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=AUDIT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(markdown, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Idempotently ingest configured GOES events and write a checkpoint audit."
    )
    parser.add_argument("--include-g18", action="store_true", help="Also ingest each event from GOES-18")
    parser.add_argument("--config", type=Path, default=PROJECT_ROOT / "config" / "config.yaml")
    parser.add_argument("--processed-root", type=Path)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--exports-dir", type=Path)
    args = parser.parse_args(argv)

    try:
        with args.config.open(encoding="utf-8") as stream:
            config = yaml.safe_load(stream)
        if not isinstance(config, dict):
            raise ValueError(f"Configuration at {args.config} must contain a YAML mapping")
        paths = config.get("paths", {})
        processed_root = args.processed_root or _resolve_path(PROJECT_ROOT, paths.get("processed", ""), "data/processed")
        raw_dir = args.raw_dir or _resolve_path(PROJECT_ROOT, paths.get("raw_tmp", ""), "data/raw_tmp")
        exports_dir = args.exports_dir or _resolve_path(PROJECT_ROOT, paths.get("exports", ""), "data/exports")
        buckets = config.get("goes", {}).get("buckets", [])
        if not isinstance(buckets, list) or not buckets:
            raise ValueError("goes.buckets must be a non-empty list")
        g16_bucket = next((bucket for bucket in buckets if bucket.endswith("goes16")), buckets[0])
        g18_bucket = next((bucket for bucket in buckets if bucket.endswith("goes18")), None)
        if args.include_g18 and g18_bucket is None:
            raise ValueError("--include-g18 requires a noaa-goes18 bucket in goes.buckets")

        events = config.get("events", {})
        ingestion_errors: dict[str, list[str]] = {}
        for event_name in _event_names(config):
            event = events.get(event_name, {}) if isinstance(events, dict) else {}
            if not isinstance(event, dict) or _parse_window(event, event_name) is None:
                print(f"Skipping {event_name}: start/end timestamps are not populated")
                continue
            for bucket in ([g16_bucket, g18_bucket] if args.include_g18 else [g16_bucket]):
                command = [
                    sys.executable,
                    "-m",
                    "src.ingestion.goes_downloader",
                    "--config",
                    str(args.config),
                    "--event",
                    event_name,
                    "--bucket",
                    str(bucket),
                    "--processed-root",
                    str(processed_root),
                    "--raw-dir",
                    str(raw_dir),
                ]
                print(f"\nRunning: {' '.join(command)}", flush=True)
                result = subprocess.run(command, cwd=PROJECT_ROOT, check=False)
                if result.returncode:
                    detail = f"{bucket}: downloader exited with status {result.returncode}"
                    ingestion_errors.setdefault(event_name, []).append(detail)
                    print(f"Ingestion failed for {event_name}: {detail}", file=sys.stderr)

        rows = collect_audit_rows(
            config,
            processed_root=processed_root,
            raw_dir=raw_dir,
            include_g18=args.include_g18,
            ingestion_errors=ingestion_errors,
        )
        total_size = _directory_size(processed_root)
        raw_count = len(list(raw_dir.glob("*.nc"))) if raw_dir.exists() else 0
        alignment_manifest = exports_dir / "event_1_g16_g18_alignment.csv"
        markdown = render_markdown_report(
            rows,
            config=config,
            include_g18=args.include_g18,
            processed_total_bytes=total_size,
            raw_tmp_nc_count=raw_count,
            processed_root=processed_root,
            raw_dir=raw_dir,
            alignment_manifest=alignment_manifest,
        )
        csv_path = exports_dir / "ingestion_audit.csv"
        md_path = exports_dir / "checkpoint2_ingestion_summary.md"
        _write_audit(rows, csv_path, markdown, md_path)
        print(f"\nAudit CSV written: {csv_path}")
        print(f"Checkpoint summary written: {md_path}")
        print(f"Processed footprint: {_format_size(total_size)}")
        print(f"Raw temporary NetCDF files remaining: {raw_count}")
        if ingestion_errors:
            return 1
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
