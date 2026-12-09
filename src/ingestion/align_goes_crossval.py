"""Pair GOES-16 and GOES-18 scans and quantify geographic outlier overlap."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import xarray as xr
import yaml
from pyproj import CRS, Transformer

from src.analysis.metrics import compute_outlier_mask
from src.ingestion.goes_downloader import scan_start_time


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_ROOT = PROJECT_ROOT / "data" / "processed"
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "config.yaml"
MANIFEST_FIELDS = (
    "scan_time_utc",
    "g16_c13_file",
    "g18_c13_file",
    "g16_c02_file",
    "g18_c02_file",
    "time_offset_sec",
)
COMBINED_FIELDS = ("event", *MANIFEST_FIELDS)
SPATIAL_FIELDS = (
    "event",
    "band",
    "matched_scan_pairs",
    "temporal_spike_rate_correlation",
    "spatial_pairs_with_shared_support",
    "mean_roi_support_overlap_fraction",
    "mean_spatial_jaccard",
    "mean_coincident_cell_fraction",
)
DEFAULT_ROI = (-5.0, 5.0, -110.0, -100.0)
PROJECTION_FIELDS = (
    "perspective_point_height",
    "semi_major_axis",
    "semi_minor_axis",
    "longitude_of_projection_origin",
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

    scans = {
        (satellite, band): _read_scan_files(root / satellite / band, band)
        for satellite in ("G16", "G18")
        for band in ("C13", "C02")
    }
    used: dict[tuple[str, str], set[Path]] = {
        key: set() for key in scans
    }
    rows: list[dict[str, str]] = []
    for ref_c13 in scans[("G16", "C13")]:
        peer_c13 = _nearest_unused(
            ref_c13.timestamp, scans[("G18", "C13")], used[("G18", "C13")],
            tolerance,
        )
        ref_c02 = _nearest_unused(
            ref_c13.timestamp, scans[("G16", "C02")], used[("G16", "C02")],
            tolerance,
        )
        if peer_c13 is None or ref_c02 is None:
            continue
        peer_c02 = _nearest_unused(
            ref_c02.timestamp, scans[("G18", "C02")], used[("G18", "C02")],
            tolerance,
        )
        if peer_c02 is None:
            continue

        used[("G16", "C13")].add(ref_c13.path)
        used[("G18", "C13")].add(peer_c13.path)
        used[("G16", "C02")].add(ref_c02.path)
        used[("G18", "C02")].add(peer_c02.path)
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


def _write_csv(
    destination: Path,
    fields: tuple[str, ...],
    rows: list[dict[str, Any]],
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _inverse_geostationary(
    x: np.ndarray,
    y: np.ndarray,
    projection: dict[str, Any],
) -> tuple[np.ndarray, np.ndarray]:
    """Map ABI fixed-grid scan angles (radians) to geodetic lat/lon degrees."""
    height, semi_major, semi_minor, lon_origin_deg = (
        float(projection[name]) for name in PROJECTION_FIELDS
    )
    sweep_axis = str(projection.get("sweep_angle_axis", "x")).lower()
    if sweep_axis not in {"x", "y"}:
        raise ValueError(f"Unsupported geostationary sweep axis: {sweep_axis!r}")
    geos_crs = CRS.from_proj4(
        f"+proj=geos +h={height} +lon_0={lon_origin_deg} "
        f"+sweep={sweep_axis} +a={semi_major} +b={semi_minor} +units=m +no_defs"
    )
    transformer = Transformer.from_crs(
        geos_crs, CRS.from_epsg(4326), always_xy=True
    )
    x_grid, y_grid = np.meshgrid(np.asarray(x), np.asarray(y))
    longitude, latitude = transformer.transform(
        x_grid * height, y_grid * height
    )
    return np.asarray(latitude), np.asarray(longitude)


def compute_spatial_overlap(
    g16_mask: np.ndarray,
    g16_x: np.ndarray,
    g16_y: np.ndarray,
    g16_projection: dict[str, Any],
    g18_mask: np.ndarray,
    g18_x: np.ndarray,
    g18_y: np.ndarray,
    g18_projection: dict[str, Any],
    *,
    roi: tuple[float, float, float, float] = DEFAULT_ROI,
    bin_size_deg: float = 0.05,
) -> dict[str, float | int]:
    """Compare binned outliers on shared ROI support.

    The coincident-cell fraction is intersection size divided by the smaller
    nonempty outlier set; spatial scores are NaN when no hit cells are present.
    """
    if bin_size_deg <= 0:
        raise ValueError("bin_size_deg must be positive")
    lat_min, lat_max, lon_min, lon_max = roi

    def cells(
        mask: np.ndarray,
        x: np.ndarray,
        y: np.ndarray,
        projection: dict[str, Any],
    ) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
        outliers = np.asarray(mask, dtype=bool)
        if outliers.shape != (len(y), len(x)):
            raise ValueError("Outlier mask shape must match y/x coordinate lengths")
        lat, lon = _inverse_geostationary(x, y, projection)
        within_roi = (
            np.isfinite(lat) & np.isfinite(lon)
            & (lat >= lat_min) & (lat < lat_max)
            & (lon >= lon_min) & (lon < lon_max)
        )
        lat_bins = np.full(lat.shape, -1, dtype=np.int32)
        lon_bins = np.full(lon.shape, -1, dtype=np.int32)
        lat_bins[within_roi] = np.floor(
            (lat[within_roi] - lat_min) / bin_size_deg
        ).astype(np.int32)
        lon_bins[within_roi] = np.floor(
            (lon[within_roi] - lon_min) / bin_size_deg
        ).astype(np.int32)
        coverage = set(zip(
            lat_bins[within_roi].tolist(), lon_bins[within_roi].tolist()
        ))
        selected = outliers & within_roi
        hits = set(zip(lat_bins[selected].tolist(), lon_bins[selected].tolist()))
        return hits, coverage

    g16_cells, g16_coverage = cells(g16_mask, g16_x, g16_y, g16_projection)
    g18_cells, g18_coverage = cells(g18_mask, g18_x, g18_y, g18_projection)
    common_coverage = g16_coverage & g18_coverage
    coverage_union = len(g16_coverage | g18_coverage)
    support_overlap = (
        len(common_coverage) / coverage_union if coverage_union else float("nan")
    )
    g16_cells &= common_coverage
    g18_cells &= common_coverage
    intersection = len(g16_cells & g18_cells)
    union = len(g16_cells | g18_cells)
    jaccard = intersection / union if union else float("nan")
    smaller_set = min(len(g16_cells), len(g18_cells))
    coincident_fraction = (
        intersection / smaller_set if smaller_set else float("nan")
    )
    return {
        "spatial_jaccard": float(jaccard),
        "coincident_cell_fraction": float(coincident_fraction),
        "roi_support_overlap_fraction": float(support_overlap),
        "shared_roi_cells": len(common_coverage),
        "intersection_cells": intersection,
        "g16_cells": len(g16_cells),
        "g18_cells": len(g18_cells),
    }


def _scan_outliers(
    path: Path,
    geo_cache: dict[
        tuple[Any, ...],
        tuple[np.ndarray, np.ndarray, np.ndarray, set[tuple[int, int]]],
    ],
    roi: tuple[float, float, float, float],
    bin_size_deg: float,
) -> tuple[set[tuple[int, int]], float, set[tuple[int, int]]]:
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        if "Rad" not in ds or "DQF" not in ds:
            raise ValueError(f"{path} must contain Rad and DQF")
        rad = np.asarray(ds["Rad"].values)
        dqf = np.asarray(ds["DQF"].values)
        mask, _ = compute_outlier_mask(rad, dqf)
        good_count = int(
            (np.isfinite(rad) & np.isfinite(dqf) & (dqf == 0)).sum()
        )
        rate = float(mask.sum() / good_count * 1e6) if good_count else float("nan")
        if "x" not in ds.coords or "y" not in ds.coords:
            raise ValueError(f"{path} must contain x/y fixed-grid coordinates")
        if "goes_imager_projection" not in ds:
            raise ValueError(f"{path} is missing goes_imager_projection")
        x = np.asarray(ds["x"].values, dtype=float)
        y = np.asarray(ds["y"].values, dtype=float)
        projection = ds["goes_imager_projection"].attrs
        missing = [key for key in PROJECTION_FIELDS if key not in projection]
        if missing:
            raise ValueError(f"{path} projection is missing {', '.join(missing)}")
        projection_values = tuple(float(projection[key]) for key in PROJECTION_FIELDS)
        sweep_axis = str(projection.get("sweep_angle_axis", "x")).lower()

    lat_min, lat_max, lon_min, lon_max = roi
    cache_key = (
        x.tobytes(), y.tobytes(), projection_values, sweep_axis, roi, bin_size_deg,
    )
    if cache_key not in geo_cache:
        projection_for_transform = dict(zip(PROJECTION_FIELDS, projection_values))
        projection_for_transform["sweep_angle_axis"] = sweep_axis
        lat, lon = _inverse_geostationary(x, y, projection_for_transform)
        valid = (
            np.isfinite(lat) & np.isfinite(lon)
            & (lat >= lat_min) & (lat < lat_max)
            & (lon >= lon_min) & (lon < lon_max)
        )
        lat_bins = np.full(lat.shape, -1, dtype=np.int32)
        lon_bins = np.full(lon.shape, -1, dtype=np.int32)
        lat_bins[valid] = np.floor(
            (lat[valid] - lat_min) / bin_size_deg
        ).astype(np.int32)
        lon_bins[valid] = np.floor(
            (lon[valid] - lon_min) / bin_size_deg
        ).astype(np.int32)
        coverage = set(zip(
            lat_bins[valid].tolist(), lon_bins[valid].tolist()
        ))
        geo_cache[cache_key] = (lat_bins, lon_bins, valid, coverage)
    lat_bins, lon_bins, valid, coverage = geo_cache[cache_key]
    selected = mask & valid
    hits = set(zip(lat_bins[selected].tolist(), lon_bins[selected].tolist()))
    return hits, rate, coverage


def compute_spatial_independence(
    event: str,
    event_root: str | Path,
    alignment_rows: list[dict[str, str]],
    *,
    roi: tuple[float, float, float, float] = DEFAULT_ROI,
    bin_size_deg: float = 0.05,
) -> list[dict[str, Any]]:
    """Summarize temporal spike-rate association and mapped spatial overlap."""
    root = Path(event_root)
    geo_cache: dict[
        tuple[Any, ...],
        tuple[np.ndarray, np.ndarray, np.ndarray, set[tuple[int, int]]],
    ] = {}
    by_band: dict[str, list[dict[str, float]]] = {"C13": [], "C02": []}
    for row in alignment_rows:
        for band in ("C13", "C02"):
            g16_cells, g16_rate, g16_coverage = _scan_outliers(
                root / row[f"g16_{band.lower()}_file"],
                geo_cache, roi, bin_size_deg,
            )
            g18_cells, g18_rate, g18_coverage = _scan_outliers(
                root / row[f"g18_{band.lower()}_file"],
                geo_cache, roi, bin_size_deg,
            )
            common_coverage = g16_coverage & g18_coverage
            coverage_union = len(g16_coverage | g18_coverage)
            support_overlap = (
                len(common_coverage) / coverage_union
                if coverage_union else float("nan")
            )
            g16_cells &= common_coverage
            g18_cells &= common_coverage
            intersection = len(g16_cells & g18_cells)
            union = len(g16_cells | g18_cells)
            smaller_set = min(len(g16_cells), len(g18_cells))
            by_band[band].append({
                "g16_rate": g16_rate,
                "g18_rate": g18_rate,
                "jaccard": intersection / union if union else float("nan"),
                "coincident": (
                    intersection / smaller_set if smaller_set else float("nan")
                ),
                "support_overlap": support_overlap,
                "shared_support": float(bool(common_coverage)),
            })

    summaries = []
    for band, pairs in by_band.items():
        g16_rates = np.array([pair["g16_rate"] for pair in pairs], dtype=float)
        g18_rates = np.array([pair["g18_rate"] for pair in pairs], dtype=float)
        finite_rates = np.isfinite(g16_rates) & np.isfinite(g18_rates)
        correlation = float("nan")
        if finite_rates.sum() >= 2:
            left, right = g16_rates[finite_rates], g18_rates[finite_rates]
            if np.std(left) > 0 and np.std(right) > 0:
                correlation = float(np.corrcoef(left, right)[0, 1])
        summaries.append({
            "event": event,
            "band": band,
            "matched_scan_pairs": len(pairs),
            "temporal_spike_rate_correlation": correlation,
            "spatial_pairs_with_shared_support": int(
                sum(pair["shared_support"] for pair in pairs)
            ),
            "mean_roi_support_overlap_fraction": float(
                np.nanmean([pair["support_overlap"] for pair in pairs])
            ) if pairs and np.isfinite([pair["support_overlap"] for pair in pairs]).any() else float("nan"),
            "mean_spatial_jaccard": float(
                np.nanmean([pair["jaccard"] for pair in pairs])
            ) if pairs and np.isfinite([pair["jaccard"] for pair in pairs]).any() else float("nan"),
            "mean_coincident_cell_fraction": float(
                np.nanmean([pair["coincident"] for pair in pairs])
            ) if pairs and np.isfinite([pair["coincident"] for pair in pairs]).any() else float("nan"),
        })
    return summaries


def load_config(path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    if not isinstance(config, dict) or not isinstance(config.get("events"), dict):
        raise ValueError(f"Configuration at {path} must define an events mapping")
    return config


def _roi_from_config(config: dict[str, Any]) -> tuple[float, float, float, float]:
    try:
        bounds = config["goes"]["roi_lat_lon"]
        return (
            float(bounds["lat_min"]), float(bounds["lat_max"]),
            float(bounds["lon_min"]), float(bounds["lon_max"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Config must define numeric goes.roi_lat_lon bounds") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Align GOES-16/18 scans and audit geographic outlier overlap."
    )
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--event")
    selection.add_argument("--all-events", action="store_true")
    parser.add_argument("--max-offset-minutes", type=float, default=5.0)
    parser.add_argument("--processed-root", type=Path, default=DEFAULT_PROCESSED_ROOT)
    parser.add_argument("--exports-dir", type=Path, default=PROJECT_ROOT / "data" / "exports")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--bin-size-deg", type=float, default=0.05)
    args = parser.parse_args(argv)
    if args.max_offset_minutes < 0:
        parser.error("--max-offset-minutes must be non-negative")
    if args.bin_size_deg <= 0:
        parser.error("--bin-size-deg must be positive")

    config = load_config(args.config)
    events = list(config["events"]) if args.all_events else [args.event or "event_1"]
    roi = _roi_from_config(config)
    tolerance = timedelta(minutes=args.max_offset_minutes)
    combined_rows: list[dict[str, str]] = []
    spatial_rows: list[dict[str, Any]] = []
    for event in events:
        if event not in config["events"]:
            parser.error(f"Event {event!r} is not configured in {args.config}")
        event_root = args.processed_root / event
        rows = build_alignment_rows(event_root, tolerance=tolerance)
        event_output = args.output if len(events) == 1 and args.output else (
            args.exports_dir / f"{event}_g16_g18_alignment.csv"
        )
        _write_csv(Path(event_output), MANIFEST_FIELDS, rows)
        combined_rows.extend({"event": event, **row} for row in rows)
        spatial_rows.extend(compute_spatial_independence(
            event, event_root, rows, roi=roi, bin_size_deg=args.bin_size_deg
        ))
        print(f"{event}: {len(rows)} matched scan pairs; wrote {event_output}")

    if args.all_events:
        combined_path = args.exports_dir / "all_events_g16_g18_alignment.csv"
        spatial_path = args.exports_dir / "g16_g18_spatial_independence.csv"
        _write_csv(combined_path, COMBINED_FIELDS, combined_rows)
        _write_csv(spatial_path, SPATIAL_FIELDS, spatial_rows)
        print(f"Combined manifest: {combined_path} ({len(combined_rows)} rows)")
        print(f"Spatial independence summary: {spatial_path} ({len(spatial_rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
