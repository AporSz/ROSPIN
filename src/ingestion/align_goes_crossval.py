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
from src.analysis.stats import benjamini_hochberg_qvalues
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


def read_alignment_manifest(manifest_path: str | Path) -> list[dict[str, str]]:
    """Read and validate an existing per-event G16/G18 alignment manifest.

    Used by the read-only ``--coincidence-null`` path so the null run consumes
    the tracked baseline manifest instead of regenerating it. Raises a clear
    error if the file is missing, lacks the required columns, or is empty.
    """
    manifest = Path(manifest_path)
    if not manifest.is_file():
        raise FileNotFoundError(
            f"Alignment manifest not found: {manifest}. Generate it first with "
            "`align_goes_crossval --all-events` before running --coincidence-null."
        )
    with manifest.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        missing = [
            field for field in MANIFEST_FIELDS if field not in (reader.fieldnames or [])
        ]
        if missing:
            raise ValueError(
                f"Alignment manifest {manifest} is missing required columns: "
                + ", ".join(missing)
            )
        rows = [dict(row) for row in reader]
    if not rows:
        raise ValueError(f"Alignment manifest contains no scan pairs: {manifest}")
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


def _coincident_cell_fraction(
    left_cells: set[tuple[int, int]],
    right_cells: set[tuple[int, int]],
) -> float:
    """Intersection over the smaller nonempty set (NaN if either is empty)."""
    smaller_set = min(len(left_cells), len(right_cells))
    if not smaller_set:
        return float("nan")
    return len(left_cells & right_cells) / smaller_set


def _grid_shape(
    roi: tuple[float, float, float, float],
    bin_size_deg: float,
) -> tuple[int, int]:
    """Number of (lat, lon) bins spanning the ROI at the given cell size."""
    lat_min, lat_max, lon_min, lon_max = roi
    n_rows = int(np.ceil((lat_max - lat_min) / bin_size_deg))
    n_cols = int(np.ceil((lon_max - lon_min) / bin_size_deg))
    return max(n_rows, 1), max(n_cols, 1)


def shift_null_coincidence(
    g16_cells: set[tuple[int, int]],
    g18_cells: set[tuple[int, int]],
    shared_support: set[tuple[int, int]],
    grid_shape: tuple[int, int],
    *,
    n_permutations: int = 1000,
    random_state: int | None = 42,
) -> dict[str, float | int]:
    """Shift-null baseline for one scan pair's coincident-cell fraction.

    The observed coincidence is the real intersection of the two satellites'
    binned outlier cells on their shared ROI support. The null repeatedly
    applies a random non-trivial integer toroidal (row, col) shift to the G16
    cell set across the ``grid_shape`` lattice, re-restricts the shifted cells
    to ``shared_support`` (so the comparison stays on the geography both
    satellites actually cover), and recomputes the coincident-cell fraction
    against the unshifted G18 cells. A null-based p-value using the
    ``(1 + count) / (n + 1)`` convention asks how often a co-registration of
    the same scene would reach the observed coincidence by chance.

    Interpretation: a small p-value (observed in the upper tail of the null)
    means the two masks coincide more than shifting one of them around the
    shared footprint would produce, i.e. beyond shared scene structure. A large
    p-value means the observed overlap is consistent with viewing the same
    cloud/surface field, so shared scene structure explains it.

    Returns ``observed``/``null_mean``/``p_value``/``effect_size`` as NaN and
    ``n_null = 0`` when either restricted cell set is empty (no hits to test).
    """
    if n_permutations < 1:
        raise ValueError("n_permutations must be positive")
    g16_cells = g16_cells & shared_support
    g18_cells = g18_cells & shared_support
    observed = _coincident_cell_fraction(g16_cells, g18_cells)
    result: dict[str, float | int] = {
        "observed": observed,
        "null_mean": float("nan"),
        "p_value": float("nan"),
        "effect_size": float("nan"),
        "n_null": 0,
        "g16_hit_cells": len(g16_cells),
        "g18_hit_cells": len(g18_cells),
    }
    if not np.isfinite(observed):
        return result

    n_rows, n_cols = grid_shape
    rng = np.random.default_rng(random_state)
    g16_rows = np.array([cell[0] for cell in g16_cells], dtype=np.int64)
    g16_cols = np.array([cell[1] for cell in g16_cells], dtype=np.int64)
    # Vectorized membership lookups keyed by a flattened row*n_cols + col index.
    # A toroidal shift is a bijection on the full grid, so distinct G16 cells
    # stay distinct after shifting; counting survivors therefore matches the
    # size of the Python-set formulation exactly (no dedup needed). The null
    # coincident fraction stays intersection / min(len(shifted), len(g18)).
    grid_size = n_rows * n_cols
    support_lookup = np.zeros(grid_size, dtype=bool)
    for row, col in shared_support:
        if 0 <= row < n_rows and 0 <= col < n_cols:
            support_lookup[row * n_cols + col] = True
    g18_lookup = np.zeros(grid_size, dtype=bool)
    for row, col in g18_cells:
        g18_lookup[row * n_cols + col] = True
    g18_size = len(g18_cells)
    null = np.empty(n_permutations, dtype=float)
    for index in range(n_permutations):
        # Draw a non-identity (row, col) toroidal shift; retry on (0, 0).
        # This RNG draw order is preserved exactly from the set-based version.
        while True:
            row_shift = int(rng.integers(0, n_rows))
            col_shift = int(rng.integers(0, n_cols))
            if row_shift or col_shift:
                break
        shifted_rows = (g16_rows + row_shift) % n_rows
        shifted_cols = (g16_cols + col_shift) % n_cols
        shifted_flat = shifted_rows * n_cols + shifted_cols
        on_support = support_lookup[shifted_flat]
        shifted_size = int(np.count_nonzero(on_support))
        smaller_set = min(shifted_size, g18_size)
        if not smaller_set:
            null[index] = float("nan")
            continue
        intersection = int(np.count_nonzero(g18_lookup[shifted_flat[on_support]]))
        null[index] = intersection / smaller_set
    finite_null = null[np.isfinite(null)]
    if finite_null.size == 0:
        return result
    null_mean = float(np.mean(finite_null))
    p_value = (1 + np.count_nonzero(finite_null >= observed)) / (finite_null.size + 1)
    result.update({
        "null_mean": null_mean,
        "p_value": float(p_value),
        "effect_size": float(observed - null_mean),
        "n_null": int(finite_null.size),
    })
    return result


def compute_coincidence_null_summary(
    event: str,
    event_root: str | Path,
    alignment_rows: list[dict[str, str]],
    *,
    roi: tuple[float, float, float, float] = DEFAULT_ROI,
    bin_size_deg: float = 0.05,
    n_permutations: int = 1000,
    random_state: int = 42,
) -> list[dict[str, Any]]:
    """Per-(event, band) shift-null summary of G16/G18 outlier coincidence.

    Computes :func:`shift_null_coincidence` for every matched scan pair, then
    aggregates per band: the observed mean coincident-cell fraction, the null
    mean, an effect size (observed minus null mean), and a combined p-value
    from the per-pair null exceedances via the ``(1 + count) / (n + 1)``
    convention. The returned rows carry raw p-values; Benjamini-Hochberg
    q-values across the (event, band) family are added by the caller
    (:func:`main`) so the correction spans the whole family at once.
    """
    root = Path(event_root)
    geo_cache: dict[
        tuple[Any, ...],
        tuple[np.ndarray, np.ndarray, np.ndarray, set[tuple[int, int]]],
    ] = {}
    grid_shape = _grid_shape(roi, bin_size_deg)
    by_band: dict[str, list[dict[str, float | int]]] = {"C13": [], "C02": []}
    for pair_index, row in enumerate(alignment_rows):
        for band in ("C13", "C02"):
            g16_cells, _, g16_coverage = _scan_outliers(
                root / row[f"g16_{band.lower()}_file"],
                geo_cache, roi, bin_size_deg,
            )
            g18_cells, _, g18_coverage = _scan_outliers(
                root / row[f"g18_{band.lower()}_file"],
                geo_cache, roi, bin_size_deg,
            )
            shared_support = g16_coverage & g18_coverage
            # Decorrelate the per-pair RNG so pairs do not share a shift stream.
            pair_result = shift_null_coincidence(
                g16_cells, g18_cells, shared_support, grid_shape,
                n_permutations=n_permutations,
                random_state=random_state + pair_index,
            )
            by_band[band].append(pair_result)

    summaries: list[dict[str, Any]] = []
    for band, pairs in by_band.items():
        observed = np.array([pair["observed"] for pair in pairs], dtype=float)
        null_means = np.array([pair["null_mean"] for pair in pairs], dtype=float)
        testable = [pair for pair in pairs if pair["n_null"] > 0]
        # Combined exceedance count across all testable pairs' null draws.
        total_null = sum(int(pair["n_null"]) for pair in testable)
        total_exceed = sum(
            int(round((pair["p_value"] * (pair["n_null"] + 1)) - 1))
            for pair in testable
        )
        combined_p = (
            (1 + total_exceed) / (total_null + 1)
            if total_null else float("nan")
        )
        obs_mean = (
            float(np.nanmean(observed)) if np.isfinite(observed).any()
            else float("nan")
        )
        null_mean = (
            float(np.nanmean(null_means)) if np.isfinite(null_means).any()
            else float("nan")
        )
        summaries.append({
            "event": event,
            "band": band,
            "matched_scan_pairs": len(pairs),
            "testable_pairs": len(testable),
            "mean_observed_coincident_fraction": obs_mean,
            "mean_null_coincident_fraction": null_mean,
            "effect_size": (
                obs_mean - null_mean
                if np.isfinite(obs_mean) and np.isfinite(null_mean)
                else float("nan")
            ),
            "combined_null_p_value": combined_p,
            "n_permutations": n_permutations,
            "random_state": random_state,
        })
    return summaries


COINCIDENCE_NULL_FIELDS = (
    "event",
    "band",
    "matched_scan_pairs",
    "testable_pairs",
    "mean_observed_coincident_fraction",
    "mean_null_coincident_fraction",
    "effect_size",
    "combined_null_p_value",
    "fdr_q_value",
    "n_permutations",
    "random_state",
)


def _cells_to_flat(
    cells: set[tuple[int, int]],
    n_cols: int,
) -> np.ndarray:
    """Flatten a (row, col) cell set to sorted row*n_cols + col indices."""
    if not cells:
        return np.empty(0, dtype=np.int64)
    flat = np.fromiter(
        (row * n_cols + col for row, col in cells),
        dtype=np.int64,
        count=len(cells),
    )
    flat.sort()
    return flat


def _flat_coincident_fraction(
    left_flat: np.ndarray,
    right_lookup: np.ndarray,
    right_size: int,
) -> float:
    """Coincident-cell fraction from a flat left index array and right lookup.

    Mirrors :func:`_coincident_cell_fraction`: intersection over the smaller
    nonempty set, NaN when either side is empty. ``right_lookup`` is a boolean
    grid-size mask of the right cell set; ``right_size`` is its cardinality.
    """
    left_size = int(left_flat.size)
    smaller_set = min(left_size, right_size)
    if not smaller_set:
        return float("nan")
    intersection = int(np.count_nonzero(right_lookup[left_flat]))
    return intersection / smaller_set


def time_mismatch_null_coincidence(
    g16_cell_sets: list[set[tuple[int, int]]],
    g16_coverages: list[set[tuple[int, int]]],
    g18_cell_sets: list[set[tuple[int, int]]],
    g18_coverages: list[set[tuple[int, int]]],
    grid_shape: tuple[int, int],
    *,
    n_permutations: int = 1000,
    random_state: int | None = 42,
) -> dict[str, float | int]:
    """Time-mismatch null for simultaneous G16/G18 outlier coincidence.

    The scientific question the toroidal shift-null cannot answer: do
    *simultaneous* G16/G18 scans overlap more than *same-geography,
    different-time* scans? Same ROI, same instruments, same viewing geography,
    but decorrelated weather. If simultaneous pairs coincide no more than
    time-mismatched pairs, shared static geography fully explains the overlap.

    ``g16_cell_sets[i]`` / ``g18_cell_sets[i]`` are the binned outlier cells of
    the i-th matched (true-time) scan pair, with matching per-scan ROI
    ``*_coverages``. The observed statistic is the mean, over true-time pairs,
    of the coincident-cell fraction on each pair's shared support. The null
    repeatedly derranges the G18 scan order (every G16 scan i paired with a
    G18 scan from a different time, ``perm[i] != i``), recomputing the same
    mean coincident fraction against the appropriate shared support. The
    p-value uses the ``(1 + count) / (n + 1)`` convention.

    Interpretation: a small p-value means simultaneous pairs coincide more than
    time-shuffled pairs over the same geography, the first thing that would
    point beyond static scene structure (still not proof of focal-plane
    particle hits). A large p-value means the time-mismatch null reproduces the
    observed overlap, so shared geography explains the coincidence.

    Returns NaN statistics with ``n_null = 0`` / ``n_pairs = 0`` when fewer
    than two true-time pairs have hits on shared support (a derangement and a
    comparison both need at least two usable pairs).
    """
    if n_permutations < 1:
        raise ValueError("n_permutations must be positive")
    n = len(g16_cell_sets)
    if not (len(g16_coverages) == len(g18_cell_sets) == len(g18_coverages) == n):
        raise ValueError("cell-set and coverage lists must share one length")
    n_rows, n_cols = grid_shape
    grid_size = n_rows * n_cols

    # Precompute, per scan, the flattened hit indices and a boolean lookup, plus
    # a boolean coverage lookup, so every pairing is a vectorized membership
    # test rather than a Python-set intersection.
    g16_flat = [_cells_to_flat(cells, n_cols) for cells in g16_cell_sets]
    g18_flat = [_cells_to_flat(cells, n_cols) for cells in g18_cell_sets]

    def coverage_lookup(coverage: set[tuple[int, int]]) -> np.ndarray:
        lookup = np.zeros(grid_size, dtype=bool)
        for row, col in coverage:
            if 0 <= row < n_rows and 0 <= col < n_cols:
                lookup[row * n_cols + col] = True
        return lookup

    g16_cov_lookup = [coverage_lookup(cov) for cov in g16_coverages]
    g18_cov_lookup = [coverage_lookup(cov) for cov in g18_coverages]

    def pair_fraction(i: int, j: int) -> float:
        """Coincident fraction of G16 scan i vs G18 scan j on shared support."""
        shared = g16_cov_lookup[i] & g18_cov_lookup[j]
        left = g16_flat[i][shared[g16_flat[i]]]
        right = g18_flat[j][shared[g18_flat[j]]]
        if left.size == 0 or right.size == 0:
            return float("nan")
        right_lookup = np.zeros(grid_size, dtype=bool)
        right_lookup[right] = True
        return _flat_coincident_fraction(left, right_lookup, int(right.size))

    observed_pairs = np.array(
        [pair_fraction(i, i) for i in range(n)], dtype=float
    )
    usable = np.isfinite(observed_pairs)
    n_usable = int(usable.sum())
    result: dict[str, float | int] = {
        "observed": float("nan"),
        "null_mean": float("nan"),
        "p_value": float("nan"),
        "effect_size": float("nan"),
        "n_null": 0,
        "n_pairs": n_usable,
    }
    # A derangement over usable indices needs at least two of them.
    if n_usable < 2:
        return result
    observed = float(np.nanmean(observed_pairs))
    result["observed"] = observed

    usable_idx = np.flatnonzero(usable)
    rng = np.random.default_rng(random_state)
    null = np.empty(n_permutations, dtype=float)
    for index in range(n_permutations):
        # Derange the usable G18 scans: permute until no index maps to itself,
        # so every pairing is a genuine different-time pairing.
        while True:
            perm = rng.permutation(usable_idx)
            if not np.any(perm == usable_idx):
                break
        fractions = np.array(
            [pair_fraction(int(i), int(j)) for i, j in zip(usable_idx, perm)],
            dtype=float,
        )
        null[index] = (
            float(np.nanmean(fractions)) if np.isfinite(fractions).any()
            else float("nan")
        )
    finite_null = null[np.isfinite(null)]
    if finite_null.size == 0:
        return result
    null_mean = float(np.mean(finite_null))
    p_value = (1 + np.count_nonzero(finite_null >= observed)) / (finite_null.size + 1)
    result.update({
        "null_mean": null_mean,
        "p_value": float(p_value),
        "effect_size": float(observed - null_mean),
        "n_null": int(finite_null.size),
    })
    return result


def compute_time_mismatch_null_summary(
    event: str,
    event_root: str | Path,
    alignment_rows: list[dict[str, str]],
    *,
    roi: tuple[float, float, float, float] = DEFAULT_ROI,
    bin_size_deg: float = 0.05,
    n_permutations: int = 1000,
    random_state: int = 42,
) -> list[dict[str, Any]]:
    """Per-(event, band) time-mismatch null of G16/G18 outlier coincidence.

    Reads every matched scan pair's binned outlier cells (reusing
    :func:`_scan_outliers`), then runs :func:`time_mismatch_null_coincidence`
    once per band over all that band's pairs. The returned rows carry raw
    p-values; Benjamini-Hochberg q-values across the (event, band) family are
    added by the caller (:func:`main`).
    """
    root = Path(event_root)
    geo_cache: dict[
        tuple[Any, ...],
        tuple[np.ndarray, np.ndarray, np.ndarray, set[tuple[int, int]]],
    ] = {}
    grid_shape = _grid_shape(roi, bin_size_deg)
    collected: dict[str, dict[str, list[set[tuple[int, int]]]]] = {
        band: {"g16": [], "g16_cov": [], "g18": [], "g18_cov": []}
        for band in ("C13", "C02")
    }
    for row in alignment_rows:
        for band in ("C13", "C02"):
            g16_cells, _, g16_coverage = _scan_outliers(
                root / row[f"g16_{band.lower()}_file"],
                geo_cache, roi, bin_size_deg,
            )
            g18_cells, _, g18_coverage = _scan_outliers(
                root / row[f"g18_{band.lower()}_file"],
                geo_cache, roi, bin_size_deg,
            )
            collected[band]["g16"].append(g16_cells)
            collected[band]["g16_cov"].append(g16_coverage)
            collected[band]["g18"].append(g18_cells)
            collected[band]["g18_cov"].append(g18_coverage)

    summaries: list[dict[str, Any]] = []
    for band in ("C13", "C02"):
        store = collected[band]
        null_result = time_mismatch_null_coincidence(
            store["g16"], store["g16_cov"], store["g18"], store["g18_cov"],
            grid_shape, n_permutations=n_permutations, random_state=random_state,
        )
        summaries.append({
            "event": event,
            "band": band,
            "matched_scan_pairs": len(store["g16"]),
            "testable_pairs": int(null_result["n_pairs"]),
            "mean_observed_coincident_fraction": null_result["observed"],
            "mean_null_coincident_fraction": null_result["null_mean"],
            "effect_size": null_result["effect_size"],
            "time_mismatch_p_value": null_result["p_value"],
            "n_permutations": n_permutations,
            "random_state": random_state,
        })
    return summaries


TIME_MISMATCH_NULL_FIELDS = (
    "event",
    "band",
    "matched_scan_pairs",
    "testable_pairs",
    "mean_observed_coincident_fraction",
    "mean_null_coincident_fraction",
    "effect_size",
    "time_mismatch_p_value",
    "fdr_q_value",
    "n_permutations",
    "random_state",
)


def _display_path(path: Path) -> str:
    # Absolutize lexically without Path.resolve(): resolving would follow the
    # data/processed symlink out to /mnt/drive2/..., which is outside
    # PROJECT_ROOT, so relative_to() would raise and leak the mount path.
    absolute = path if path.is_absolute() else (PROJECT_ROOT / path)
    try:
        return absolute.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path)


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
    parser.add_argument(
        "--coincidence-null",
        action="store_true",
        help=(
            "Read-only: compute the G16/G18 shift-null coincidence baseline "
            "from the existing per-event alignment manifests and write only "
            "data/exports/experimental/g16_g18_coincidence_null.csv. Does not "
            "regenerate or overwrite the tracked alignment/spatial baselines."
        ),
    )
    parser.add_argument(
        "--time-mismatch-null",
        action="store_true",
        help=(
            "Read-only: compute the G16/G18 time-mismatch null (simultaneous "
            "vs same-geography/different-time coincidence) from the existing "
            "per-event alignment manifests and write only data/exports/"
            "experimental/g16_g18_time_mismatch_null.csv. Does not regenerate "
            "or overwrite the tracked alignment/spatial baselines."
        ),
    )
    parser.add_argument("--null-permutations", type=int, default=1000)
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args(argv)
    if args.coincidence_null and args.time_mismatch_null:
        parser.error("--coincidence-null and --time-mismatch-null are mutually exclusive")
    if args.max_offset_minutes < 0:
        parser.error("--max-offset-minutes must be non-negative")
    if args.bin_size_deg <= 0:
        parser.error("--bin-size-deg must be positive")
    if args.null_permutations < 1:
        parser.error("--null-permutations must be positive")

    config = load_config(args.config)
    events = list(config["events"]) if args.all_events else [args.event or "event_1"]
    roi = _roi_from_config(config)
    for event in events:
        if event not in config["events"]:
            parser.error(f"Event {event!r} is not configured in {args.config}")

    if args.coincidence_null:
        # Read-only path: consume existing tracked alignment manifests and
        # write only the experimental null CSV. Never regenerate or overwrite
        # the protected alignment / spatial-independence baselines.
        null_rows: list[dict[str, Any]] = []
        for event in events:
            event_root = args.processed_root / event
            manifest_path = args.exports_dir / f"{event}_g16_g18_alignment.csv"
            try:
                rows = read_alignment_manifest(manifest_path)
            except (FileNotFoundError, ValueError) as exc:
                parser.error(str(exc))
            null_rows.extend(compute_coincidence_null_summary(
                event, event_root, rows, roi=roi,
                bin_size_deg=args.bin_size_deg,
                n_permutations=args.null_permutations,
                random_state=args.random_state,
            ))
            print(f"{event}: {len(rows)} matched scan pairs from {manifest_path}")
        q_values = benjamini_hochberg_qvalues(
            np.array([row["combined_null_p_value"] for row in null_rows], dtype=float)
        )
        for row, q_value in zip(null_rows, q_values):
            row["fdr_q_value"] = float(q_value)
        null_path = args.exports_dir / "experimental" / "g16_g18_coincidence_null.csv"
        _write_csv(null_path, COINCIDENCE_NULL_FIELDS, null_rows)
        print(
            f"Coincidence shift-null summary: {_display_path(null_path)} "
            f"({len(null_rows)} rows)"
        )
        return 0

    if args.time_mismatch_null:
        # Read-only path, same guarantees as --coincidence-null: consume the
        # tracked manifests and write only the experimental time-mismatch CSV.
        mismatch_rows: list[dict[str, Any]] = []
        for event in events:
            event_root = args.processed_root / event
            manifest_path = args.exports_dir / f"{event}_g16_g18_alignment.csv"
            try:
                rows = read_alignment_manifest(manifest_path)
            except (FileNotFoundError, ValueError) as exc:
                parser.error(str(exc))
            mismatch_rows.extend(compute_time_mismatch_null_summary(
                event, event_root, rows, roi=roi,
                bin_size_deg=args.bin_size_deg,
                n_permutations=args.null_permutations,
                random_state=args.random_state,
            ))
            print(f"{event}: {len(rows)} matched scan pairs from {manifest_path}")
        q_values = benjamini_hochberg_qvalues(
            np.array([row["time_mismatch_p_value"] for row in mismatch_rows], dtype=float)
        )
        for row, q_value in zip(mismatch_rows, q_values):
            row["fdr_q_value"] = float(q_value)
        mismatch_path = (
            args.exports_dir / "experimental" / "g16_g18_time_mismatch_null.csv"
        )
        _write_csv(mismatch_path, TIME_MISMATCH_NULL_FIELDS, mismatch_rows)
        print(
            f"Time-mismatch null summary: {_display_path(mismatch_path)} "
            f"({len(mismatch_rows)} rows)"
        )
        return 0

    tolerance = timedelta(minutes=args.max_offset_minutes)
    combined_rows: list[dict[str, str]] = []
    spatial_rows: list[dict[str, Any]] = []
    for event in events:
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
