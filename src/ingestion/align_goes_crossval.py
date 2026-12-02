"""Pair GOES-16 and GOES-18 cropped scans into a timestamp manifest."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.ingestion.goes_downloader import scan_start_time


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_ROOT = PROJECT_ROOT / "data" / "processed"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "exports" / "event_1_g16_g18_alignment.csv"
MANIFEST_FIELDS = (
    "scan_time_utc",
    "g16_c13_file",
    "g18_c13_file",
    "g16_c02_file",
    "g18_c02_file",
    "time_offset_sec",
)


@dataclass(frozen=True)
class ScanFile:
    path: Path
    timestamp: datetime


def _read_scan_files(directory: Path, band: str) -> list[ScanFile]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Missing processed GOES band directory: {directory}")
    scans = [
        ScanFile(path=path, timestamp=scan_start_time(path.name))
        for path in directory.glob("*.nc")
        if path.is_file()
    ]
    return sorted(scans, key=lambda scan: (scan.timestamp, scan.path.name))


def _nearest_unused(
    target: datetime,
    candidates: list[ScanFile],
    used: set[Path],
    tolerance: timedelta,
) -> ScanFile | None:
    eligible = [
        candidate
        for candidate in candidates
        if candidate.path not in used
        and abs(candidate.timestamp - target) <= tolerance
    ]
    if not eligible:
        return None
    return min(
        eligible,
        key=lambda candidate: (
            abs(candidate.timestamp - target),
            candidate.timestamp,
            candidate.path.name,
        ),
    )


def _closest_same_satellite_band(
    target: datetime,
    candidates: list[ScanFile],
    tolerance: timedelta,
) -> ScanFile | None:
    eligible = [
        candidate
        for candidate in candidates
        if abs(candidate.timestamp - target) <= tolerance
    ]
    if not eligible:
        return None
    return min(
        eligible,
        key=lambda candidate: (
            abs(candidate.timestamp - target),
            candidate.timestamp,
            candidate.path.name,
        ),
    )


def _relative_scan_path(event_root: Path, scan: ScanFile) -> str:
    return scan.path.relative_to(event_root).as_posix()


def build_alignment_rows(
    event_root: str | Path,
    *,
    tolerance: timedelta = timedelta(minutes=5),
) -> list[dict[str, str]]:
    root = Path(event_root)
    if not root.is_absolute():
        root = PROJECT_ROOT / root

    g16_c13 = _read_scan_files(root / "G16" / "C13", "C13")
    g18_c13 = _read_scan_files(root / "G18" / "C13", "C13")
    g16_c02 = _read_scan_files(root / "G16" / "C02", "C02")
    g18_c02 = _read_scan_files(root / "G18" / "C02", "C02")

    used_g18_c13: set[Path] = set()
    rows: list[dict[str, str]] = []
    for ref_c13 in g16_c13:
        peer_c13 = _nearest_unused(
            ref_c13.timestamp,
            g18_c13,
            used_g18_c13,
            tolerance,
        )
        if peer_c13 is None:
            continue

        ref_c02 = _closest_same_satellite_band(
            ref_c13.timestamp, g16_c02, tolerance
        )
        peer_c02 = _closest_same_satellite_band(
            peer_c13.timestamp, g18_c02, tolerance
        )
        if ref_c02 is None or peer_c02 is None:
            continue

        used_g18_c13.add(peer_c13.path)
        rows.append(
            {
                "scan_time_utc": (
                    ref_c13.timestamp.astimezone(timezone.utc)
                    .isoformat(timespec="milliseconds")
                    .replace("+00:00", "Z")
                ),
                "g16_c13_file": _relative_scan_path(root, ref_c13),
                "g18_c13_file": _relative_scan_path(root, peer_c13),
                "g16_c02_file": _relative_scan_path(root, ref_c02),
                "g18_c02_file": _relative_scan_path(root, peer_c02),
                "time_offset_sec": (
                    f"{(peer_c13.timestamp - ref_c13.timestamp).total_seconds():.3f}"
                ),
            }
        )

    return rows


def write_manifest(
    event_root: str | Path,
    output_path: str | Path = DEFAULT_OUTPUT,
    *,
    tolerance: timedelta = timedelta(minutes=5),
) -> list[dict[str, str]]:
    rows = build_alignment_rows(event_root, tolerance=tolerance)
    destination = Path(output_path)
    if not destination.is_absolute():
        destination = PROJECT_ROOT / destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Matched scan pairs: {len(rows)}")
    print(f"Maximum allowed time difference: {tolerance.total_seconds():.0f} seconds")
    print(f"Manifest written: {destination}")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Align GOES-16 and GOES-18 processed scan filenames."
    )
    parser.add_argument("--event", default="event_1")
    parser.add_argument("--max-offset-minutes", type=float, default=5.0)
    parser.add_argument("--processed-root", type=Path, default=DEFAULT_PROCESSED_ROOT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.max_offset_minutes < 0:
        parser.error("--max-offset-minutes must be non-negative")
    event_root = args.processed_root / args.event
    output = args.output or (
        PROJECT_ROOT / "data" / "exports" / f"{args.event}_g16_g18_alignment.csv"
    )
    write_manifest(
        event_root,
        output,
        tolerance=timedelta(minutes=args.max_offset_minutes),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
