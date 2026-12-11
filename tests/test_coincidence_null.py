"""Offline tests for the G16/G18 shift-null coincidence baseline."""
from __future__ import annotations

from pathlib import Path

import csv

import numpy as np
import pytest
import xarray as xr
import yaml
from pyproj import CRS, Transformer

from src.ingestion.align_goes_crossval import (
    COINCIDENCE_NULL_FIELDS,
    MANIFEST_FIELDS,
    TIME_MISMATCH_NULL_FIELDS,
    compute_coincidence_null_summary,
    main,
    shift_null_coincidence,
    time_mismatch_null_coincidence,
)


GRID = (20, 20)
FULL_SUPPORT = {(row, col) for row in range(GRID[0]) for col in range(GRID[1])}


# Oracle values recorded from the pre-optimization set-based implementation of
# shift_null_coincidence (seed-fixed). The vectorized version must reproduce
# these bit-for-bit; any drift means the null changed, not just got faster.
_PARITY_ORACLE = {
    "coincident": {
        "observed": 1.0,
        "null_mean": 0.09144444444444443,
        "p_value": 0.001996007984031936,
        "effect_size": 0.9085555555555556,
        "n_null": 500,
        "g16_hit_cells": 36,
        "g18_hit_cells": 36,
    },
    "scene": {
        "observed": 0.1,
        "null_mean": 0.09709999999999999,
        "p_value": 0.5748502994011976,
        "effect_size": 0.0029000000000000137,
        "n_null": 500,
        "g16_hit_cells": 40,
        "g18_hit_cells": 40,
    },
    "partial": {
        "observed": 0.4444444444444444,
        "null_mean": 0.09462962962962963,
        "p_value": 0.07308970099667775,
        "effect_size": 0.3498148148148148,
        "n_null": 300,
        "g16_hit_cells": 36,
        "g18_hit_cells": 36,
    },
}


def test_shift_null_matches_pre_optimization_oracle():
    # Coincident fixture.
    g16c = {(r, c) for r in range(2, 8) for c in range(2, 8)}
    g18c = set(g16c)
    # Scene-driven fixture (identical RNG seed/draws to the oracle capture).
    rng = np.random.default_rng(7)
    all_cells = sorted(FULL_SUPPORT)
    g16s = {all_cells[i] for i in rng.choice(len(all_cells), size=40, replace=False)}
    g18s = {all_cells[i] for i in rng.choice(len(all_cells), size=40, replace=False)}
    # Asymmetric partial-overlap fixture.
    g16p = {(r, c) for r in range(3, 9) for c in range(4, 10)}
    g18p = {(r, c) for r in range(5, 11) for c in range(6, 12)}

    cases = {
        "coincident": (g16c, g18c, 500, 42),
        "scene": (g16s, g18s, 500, 42),
        "partial": (g16p, g18p, 300, 123),
    }
    for name, (g16, g18, n_perm, seed) in cases.items():
        result = shift_null_coincidence(
            g16, g18, FULL_SUPPORT, GRID,
            n_permutations=n_perm, random_state=seed,
        )
        expected = _PARITY_ORACLE[name]
        assert result.keys() == expected.keys()
        for key, value in expected.items():
            # Exact equality: the optimization must not perturb any statistic.
            assert result[key] == value, f"{name}.{key}: {result[key]} != {value}"


def test_coincident_masks_land_in_upper_tail():
    # G16 and G18 share many hit cells; genuine coincidence beyond chance.
    g16 = {(r, c) for r in range(2, 8) for c in range(2, 8)}
    g18 = set(g16)
    result = shift_null_coincidence(
        g16, g18, FULL_SUPPORT, GRID, n_permutations=200, random_state=42
    )
    assert result["observed"] == 1.0
    assert result["effect_size"] > 0.5
    assert result["p_value"] < 0.05


def test_scene_driven_masks_sit_inside_null():
    # Each satellite has the same number of hits, but the G16 cells are spread
    # so that random toroidal shifts reproduce the observed overlap by chance.
    rng = np.random.default_rng(7)
    all_cells = sorted(FULL_SUPPORT)
    g16_idx = rng.choice(len(all_cells), size=40, replace=False)
    g18_idx = rng.choice(len(all_cells), size=40, replace=False)
    g16 = {all_cells[i] for i in g16_idx}
    g18 = {all_cells[i] for i in g18_idx}
    result = shift_null_coincidence(
        g16, g18, FULL_SUPPORT, GRID, n_permutations=200, random_state=42
    )
    assert np.isfinite(result["observed"])
    assert result["p_value"] > 0.2
    assert abs(result["effect_size"]) < 0.2


def test_determinism_with_fixed_random_state():
    g16 = {(r, c) for r in range(3, 9) for c in range(4, 10)}
    g18 = {(r, c) for r in range(5, 11) for c in range(6, 12)}
    first = shift_null_coincidence(
        g16, g18, FULL_SUPPORT, GRID, n_permutations=150, random_state=123
    )
    second = shift_null_coincidence(
        g16, g18, FULL_SUPPORT, GRID, n_permutations=150, random_state=123
    )
    assert first == second


def test_empty_shared_support_returns_nan_safely():
    g16 = {(r, c) for r in range(2, 8) for c in range(2, 8)}
    empty = shift_null_coincidence(
        g16, set(), FULL_SUPPORT, GRID, n_permutations=100, random_state=42
    )
    assert np.isnan(empty["observed"])
    assert np.isnan(empty["p_value"])
    assert np.isnan(empty["null_mean"])
    assert empty["n_null"] == 0

    no_support = shift_null_coincidence(
        g16, g16, set(), GRID, n_permutations=100, random_state=42
    )
    assert np.isnan(no_support["observed"])
    assert no_support["n_null"] == 0


def test_rejects_non_positive_permutations():
    g16 = {(1, 1)}
    with pytest.raises(ValueError):
        shift_null_coincidence(g16, g16, FULL_SUPPORT, GRID, n_permutations=0)


# --- End-to-end through synthetic NetCDFs on a projected ROI grid ---

ROI = (-5.0, 5.0, -110.0, -100.0)


def _projected_equatorial_grid(longitude_origin: float):
    height = 35_786_023.0
    projection = {
        "perspective_point_height": height,
        "semi_major_axis": 6_378_137.0,
        "semi_minor_axis": 6_356_752.31414,
        "longitude_of_projection_origin": longitude_origin,
        "sweep_angle_axis": "x",
    }
    crs = CRS.from_proj4(
        f"+proj=geos +h={height} +lon_0={longitude_origin} +sweep=x "
        f"+a={projection['semi_major_axis']} +b={projection['semi_minor_axis']} "
        "+units=m +no_defs"
    )
    transformer = Transformer.from_crs(CRS.from_epsg(4326), crs, always_xy=True)
    longitudes = np.linspace(-109.9, -100.1, 60)
    latitudes = np.linspace(-4.9, 4.9, 60)
    # Sample the y axis along the origin meridian so the forward projection
    # stays on the visible disk (lon=0 would fall off a -105 disk).
    x_m, _ = transformer.transform(longitudes, np.zeros_like(longitudes))
    _, y_m = transformer.transform(
        np.full_like(latitudes, longitude_origin), latitudes
    )
    return (
        projection,
        np.asarray(x_m / height),
        np.asarray(y_m / height),
        latitudes,
        longitudes,
    )


def _write_scan(
    path: Path, projection, x, y, hot_pixels: list[tuple[int, int]],
    *, noise_seed: int = 0,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # A faintly noisy background gives a nonzero MAD scale so the 5-sigma
    # detector has a defined threshold; the hot pixels sit far above it.
    noise = np.random.default_rng(noise_seed).normal(5.0, 0.05, size=(len(y), len(x)))
    rad = noise.astype(np.float32)
    for row, col in hot_pixels:
        rad[row, col] = 5000.0
    dqf = np.zeros((len(y), len(x)), dtype=np.float32)
    dataset = xr.Dataset(
        {
            "Rad": (("y", "x"), rad),
            "DQF": (("y", "x"), dqf),
            "goes_imager_projection": ((), np.int32(0), dict(projection)),
        },
        coords={"x": ("x", np.asarray(x, dtype=float)),
                "y": ("y", np.asarray(y, dtype=float))},
    )
    dataset.to_netcdf(path, engine="h5netcdf")


def test_end_to_end_summary_over_synthetic_pair(tmp_path):
    event_root = tmp_path / "processed" / "event_1"
    # Two near-nadir viewing origins that both cleanly see the ROI; the point of
    # this fixture is the coincidence statistic, not realistic dual parallax.
    g16_proj, g16_x, g16_y, _, _ = _projected_equatorial_grid(-105.0)
    g18_proj, g18_x, g18_y, _, _ = _projected_equatorial_grid(-105.0)
    # Same hot pixels on both satellites -> strong coincidence on shared grid.
    hot = [(r, c) for r in range(20, 40) for c in range(20, 40, 2)]
    rows = []
    refs = {}
    for satellite, proj, x, y in (
        ("G16", g16_proj, g16_x, g16_y),
        ("G18", g18_proj, g18_x, g18_y),
    ):
        for band in ("C13", "C02"):
            rel = f"{satellite}/{band}/scan.nc"
            _write_scan(event_root / rel, proj, x, y, hot, noise_seed=2)
            refs[f"{satellite.lower()}_{band.lower()}_file"] = rel
    rows = [refs]

    summaries = compute_coincidence_null_summary(
        "event_1", event_root, rows, roi=ROI,
        bin_size_deg=0.05, n_permutations=100, random_state=42,
    )
    assert {s["band"] for s in summaries} == {"C13", "C02"}
    for summary in summaries:
        assert set(summary) <= set(COINCIDENCE_NULL_FIELDS) | {"fdr_q_value"}
        assert summary["matched_scan_pairs"] == 1
        assert summary["testable_pairs"] == 1
        assert summary["mean_observed_coincident_fraction"] == pytest.approx(1.0)
        assert summary["effect_size"] > 0.0
        assert summary["combined_null_p_value"] < 0.05


def _rows_equal(left: list[dict], right: list[dict]) -> bool:
    if len(left) != len(right):
        return False
    for lrow, rrow in zip(left, right):
        if lrow.keys() != rrow.keys():
            return False
        for key in lrow:
            lval, rval = lrow[key], rrow[key]
            if isinstance(lval, float) and isinstance(rval, float):
                if np.isnan(lval) and np.isnan(rval):
                    continue
            if lval != rval:
                return False
    return True


def test_end_to_end_determinism(tmp_path):
    event_root = tmp_path / "processed" / "event_1"
    g16_proj, g16_x, g16_y, _, _ = _projected_equatorial_grid(-105.0)
    g18_proj, g18_x, g18_y, _, _ = _projected_equatorial_grid(-105.0)
    # Partially overlapping hot pixels so the null is testable and non-trivial.
    hot16 = [(r, c) for r in range(15, 45) for c in range(15, 45, 3)]
    hot18 = [(r, c) for r in range(25, 45) for c in range(15, 45, 3)]
    refs = {}
    for satellite, proj, x, y, hot in (
        ("G16", g16_proj, g16_x, g16_y, hot16),
        ("G18", g18_proj, g18_x, g18_y, hot18),
    ):
        for band in ("C13", "C02"):
            rel = f"{satellite}/{band}/scan.nc"
            _write_scan(event_root / rel, proj, x, y, hot, noise_seed=1)
            refs[f"{satellite.lower()}_{band.lower()}_file"] = rel
    rows = [refs]

    first = compute_coincidence_null_summary(
        "event_1", event_root, rows, roi=ROI,
        bin_size_deg=0.05, n_permutations=120, random_state=42,
    )
    second = compute_coincidence_null_summary(
        "event_1", event_root, rows, roi=ROI,
        bin_size_deg=0.05, n_permutations=120, random_state=42,
    )
    assert _rows_equal(first, second)
    assert all(summary["testable_pairs"] == 1 for summary in first)


def _write_manifest(path: Path, refs: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "scan_time_utc": "2024-05-10T18:00:00.000Z",
        "g16_c13_file": refs["g16_c13_file"],
        "g18_c13_file": refs["g18_c13_file"],
        "g16_c02_file": refs["g16_c02_file"],
        "g18_c02_file": refs["g18_c02_file"],
        "time_offset_sec": "0.000",
    }
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerow(row)


def test_cli_coincidence_null_is_read_only_against_baseline_exports(tmp_path):
    processed_root = tmp_path / "processed"
    event_root = processed_root / "event_1"
    exports_dir = tmp_path / "exports"
    g16_proj, g16_x, g16_y, _, _ = _projected_equatorial_grid(-105.0)
    g18_proj, g18_x, g18_y, _, _ = _projected_equatorial_grid(-105.0)
    hot = [(r, c) for r in range(20, 40) for c in range(20, 40, 2)]
    refs = {}
    for satellite, proj, x, y in (
        ("G16", g16_proj, g16_x, g16_y),
        ("G18", g18_proj, g18_x, g18_y),
    ):
        for band in ("C13", "C02"):
            rel = f"{satellite}/{band}/scan.nc"
            _write_scan(event_root / rel, proj, x, y, hot, noise_seed=2)
            refs[f"{satellite.lower()}_{band.lower()}_file"] = rel

    # The only alignment manifest the read-only path is allowed to consume.
    manifest = exports_dir / "event_1_g16_g18_alignment.csv"
    _write_manifest(manifest, refs)

    # Pre-seed the protected baseline exports with sentinel content and record
    # their bytes; the run must leave every one of them byte-for-byte unchanged.
    baseline_files = {
        "event_1_g16_g18_alignment.csv": manifest.read_bytes(),
        "all_events_g16_g18_alignment.csv": b"SENTINEL-COMBINED\n",
        "g16_g18_spatial_independence.csv": b"SENTINEL-SPATIAL\n",
    }
    for name, content in baseline_files.items():
        if name != "event_1_g16_g18_alignment.csv":
            (exports_dir / name).write_bytes(content)
    before = sorted(p.name for p in exports_dir.glob("*.csv"))

    config = {
        "goes": {"roi_lat_lon": {
            "lat_min": -5.0, "lat_max": 5.0, "lon_min": -110.0, "lon_max": -100.0,
        }},
        "events": {"event_1": {
            "start": "2024-05-10T18:00:00Z", "end": "2024-05-11T18:00:00Z",
        }},
    }
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")

    exit_code = main([
        "--event", "event_1", "--coincidence-null",
        "--null-permutations", "100", "--random-state", "42",
        "--processed-root", str(processed_root),
        "--exports-dir", str(exports_dir),
        "--config", str(config_path),
    ])
    assert exit_code == 0

    # Baselines are untouched: same set of top-level CSVs, identical bytes.
    assert sorted(p.name for p in exports_dir.glob("*.csv")) == before
    for name, content in baseline_files.items():
        assert (exports_dir / name).read_bytes() == content

    # The only new output lives under experimental/.
    null_path = exports_dir / "experimental" / "g16_g18_coincidence_null.csv"
    assert null_path.is_file()
    with null_path.open(newline="", encoding="utf-8") as stream:
        null_rows = list(csv.DictReader(stream))
    assert {row["band"] for row in null_rows} == {"C13", "C02"}
    for row in null_rows:
        assert float(row["mean_observed_coincident_fraction"]) == pytest.approx(1.0)
        assert float(row["combined_null_p_value"]) < 0.05
        assert "fdr_q_value" in row


def test_cli_coincidence_null_errors_when_manifest_missing(tmp_path):
    processed_root = tmp_path / "processed"
    (processed_root / "event_1").mkdir(parents=True)
    exports_dir = tmp_path / "exports"
    exports_dir.mkdir()
    config = {
        "goes": {"roi_lat_lon": {
            "lat_min": -5.0, "lat_max": 5.0, "lon_min": -110.0, "lon_max": -100.0,
        }},
        "events": {"event_1": {
            "start": "2024-05-10T18:00:00Z", "end": "2024-05-11T18:00:00Z",
        }},
    }
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")

    with pytest.raises(SystemExit):
        main([
            "--event", "event_1", "--coincidence-null",
            "--processed-root", str(processed_root),
            "--exports-dir", str(exports_dir),
            "--config", str(config_path),
        ])
    # No experimental output should be produced on the error path.
    assert not (exports_dir / "experimental").exists()


# --- Time-mismatch null (simultaneous vs different-time coincidence) ---

TM_GRID = (20, 20)
TM_SUPPORT = {(r, c) for r in range(TM_GRID[0]) for c in range(TM_GRID[1])}


def _const_coverages(n: int) -> list[set[tuple[int, int]]]:
    return [set(TM_SUPPORT) for _ in range(n)]


def test_time_mismatch_small_p_when_simultaneous_coincides_beyond_time():
    # Each scan time has its own distinct hit block, identical across the two
    # satellites at the SAME time but disjoint across different times. So the
    # true-time pairs coincide fully, while any time-mismatched pairing lands on
    # disjoint cells -> observed far above the time-mismatch null.
    n = 6
    g16, g18 = [], []
    for i in range(n):
        block = {(r, c) for r in range(3 * i, 3 * i + 3) for c in range(2, 6)}
        g16.append(set(block))
        g18.append(set(block))
    result = time_mismatch_null_coincidence(
        g16, _const_coverages(n), g18, _const_coverages(n), TM_GRID,
        n_permutations=200, random_state=42,
    )
    assert result["observed"] == pytest.approx(1.0)
    assert result["n_pairs"] == n
    assert result["effect_size"] > 0.5
    assert result["p_value"] < 0.05


def test_time_mismatch_large_p_when_overlap_is_pure_geography():
    # The discriminating case the toroidal null gets wrong: every scan at every
    # time has its hits in the SAME fixed cells (a persistent geographic
    # feature), identical for both satellites. Time-mismatched pairings land on
    # exactly the same cells, so the null reproduces the observed overlap.
    n = 6
    fixed = {(r, c) for r in range(4, 10) for c in range(4, 10)}
    g16 = [set(fixed) for _ in range(n)]
    g18 = [set(fixed) for _ in range(n)]
    result = time_mismatch_null_coincidence(
        g16, _const_coverages(n), g18, _const_coverages(n), TM_GRID,
        n_permutations=200, random_state=42,
    )
    assert result["observed"] == pytest.approx(1.0)
    assert result["null_mean"] == pytest.approx(1.0)
    assert result["effect_size"] == pytest.approx(0.0)
    # Pure shared geography: the time-mismatch null is indistinguishable from
    # the observed, so the p-value must be large (not significant).
    assert result["p_value"] > 0.9


def test_time_mismatch_is_deterministic_under_fixed_seed():
    rng = np.random.default_rng(11)
    n = 8
    all_cells = sorted(TM_SUPPORT)
    g16, g18 = [], []
    for _ in range(n):
        idx16 = rng.choice(len(all_cells), size=20, replace=False)
        idx18 = rng.choice(len(all_cells), size=20, replace=False)
        g16.append({all_cells[i] for i in idx16})
        g18.append({all_cells[i] for i in idx18})
    first = time_mismatch_null_coincidence(
        g16, _const_coverages(n), g18, _const_coverages(n), TM_GRID,
        n_permutations=150, random_state=7,
    )
    second = time_mismatch_null_coincidence(
        g16, _const_coverages(n), g18, _const_coverages(n), TM_GRID,
        n_permutations=150, random_state=7,
    )
    assert first == second


def test_time_mismatch_returns_nan_with_fewer_than_two_usable_pairs():
    # Only one pair has hits on shared support; a derangement is impossible.
    n = 3
    g16 = [set() for _ in range(n)]
    g18 = [set() for _ in range(n)]
    g16[0] = {(5, 5), (5, 6)}
    g18[0] = {(5, 5), (5, 6)}
    result = time_mismatch_null_coincidence(
        g16, _const_coverages(n), g18, _const_coverages(n), TM_GRID,
        n_permutations=100, random_state=42,
    )
    assert result["n_pairs"] == 1
    assert np.isnan(result["p_value"])
    assert result["n_null"] == 0


def test_time_mismatch_rejects_non_positive_permutations():
    with pytest.raises(ValueError):
        time_mismatch_null_coincidence(
            [{(1, 1)}, {(2, 2)}], _const_coverages(2),
            [{(1, 1)}, {(2, 2)}], _const_coverages(2), TM_GRID,
            n_permutations=0,
        )


def _tm_write_pair(event_root: Path, index: int, hot16, hot18) -> dict[str, str]:
    proj, x, y, _, _ = _projected_equatorial_grid(-105.0)
    refs = {}
    for satellite, hot in (("G16", hot16), ("G18", hot18)):
        for band in ("C13", "C02"):
            rel = f"{satellite}/{band}/scan_{index:03d}.nc"
            _write_scan(event_root / rel, proj, x, y, hot, noise_seed=100 + index)
            refs[f"{satellite.lower()}_{band.lower()}_file"] = rel
    return refs


def _tm_write_manifest(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        for index, refs in enumerate(rows):
            writer.writerow({
                "scan_time_utc": f"2024-05-10T{18 + index // 6:02d}:{(index * 10) % 60:02d}:00.000Z",
                "g16_c13_file": refs["g16_c13_file"],
                "g18_c13_file": refs["g18_c13_file"],
                "g16_c02_file": refs["g16_c02_file"],
                "g18_c02_file": refs["g18_c02_file"],
                "time_offset_sec": "0.000",
            })


def test_cli_time_mismatch_null_is_read_only_against_baseline_exports(tmp_path):
    processed_root = tmp_path / "processed"
    event_root = processed_root / "event_1"
    exports_dir = tmp_path / "exports"

    # Four scan times, each a distinct hot block identical across satellites at
    # the same time -> simultaneous coincidence should exceed the null.
    rows = []
    for i in range(4):
        block = [(r, c) for r in range(20 + 5 * i, 24 + 5 * i) for c in range(20, 30, 2)]
        rows.append(_tm_write_pair(event_root, i, block, block))

    manifest = exports_dir / "event_1_g16_g18_alignment.csv"
    _tm_write_manifest(manifest, rows)

    baseline_files = {
        "event_1_g16_g18_alignment.csv": manifest.read_bytes(),
        "all_events_g16_g18_alignment.csv": b"SENTINEL-COMBINED\n",
        "g16_g18_spatial_independence.csv": b"SENTINEL-SPATIAL\n",
    }
    for name, content in baseline_files.items():
        if name != "event_1_g16_g18_alignment.csv":
            (exports_dir / name).write_bytes(content)
    before = sorted(p.name for p in exports_dir.glob("*.csv"))

    config = {
        "goes": {"roi_lat_lon": {
            "lat_min": -5.0, "lat_max": 5.0, "lon_min": -110.0, "lon_max": -100.0,
        }},
        "events": {"event_1": {
            "start": "2024-05-10T18:00:00Z", "end": "2024-05-11T18:00:00Z",
        }},
    }
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")

    exit_code = main([
        "--event", "event_1", "--time-mismatch-null",
        "--null-permutations", "100", "--random-state", "42",
        "--processed-root", str(processed_root),
        "--exports-dir", str(exports_dir),
        "--config", str(config_path),
    ])
    assert exit_code == 0

    # Baselines untouched.
    assert sorted(p.name for p in exports_dir.glob("*.csv")) == before
    for name, content in baseline_files.items():
        assert (exports_dir / name).read_bytes() == content

    out_path = exports_dir / "experimental" / "g16_g18_time_mismatch_null.csv"
    assert out_path.is_file()
    with out_path.open(newline="", encoding="utf-8") as stream:
        out_rows = list(csv.DictReader(stream))
    assert list(out_rows[0].keys()) == list(TIME_MISMATCH_NULL_FIELDS)
    by_band = {row["band"]: row for row in out_rows}
    assert set(by_band) == {"C13", "C02"}
    # C13 is 24h so all 4 pairs are usable; simultaneous overlap exceeds null.
    c13 = by_band["C13"]
    assert int(c13["testable_pairs"]) == 4
    assert float(c13["mean_observed_coincident_fraction"]) == pytest.approx(1.0)
    assert float(c13["effect_size"]) > 0.0


def test_cli_time_mismatch_and_coincidence_null_are_mutually_exclusive(tmp_path):
    config = {
        "goes": {"roi_lat_lon": {
            "lat_min": -5.0, "lat_max": 5.0, "lon_min": -110.0, "lon_max": -100.0,
        }},
        "events": {"event_1": {
            "start": "2024-05-10T18:00:00Z", "end": "2024-05-11T18:00:00Z",
        }},
    }
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    with pytest.raises(SystemExit):
        main([
            "--event", "event_1",
            "--coincidence-null", "--time-mismatch-null",
            "--config", str(config_path),
        ])
