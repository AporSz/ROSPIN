---
inclusion: fileMatch
fileMatchPattern: "**/*.py"
---
# Python Conventions

## Style & Module Structure
- Start every module with a concise module docstring and `from __future__ import annotations`.
- Resolve paths relative to `PROJECT_ROOT = Path(__file__).resolve().parents[2]` (or `parents[1]` in `scripts/`) using `pathlib.Path`.
- Use PEP 604 union syntax (`X | Y`, `list[str] | None = None`) and explicit return annotations.
- Keep `src/ingestion/eumetsat_client.py` frozen unless explicitly asked to modify it.
- Implement CLI modules with:
  ```python
  def main(argv: list[str] | None = None) -> int:
      ...

  if __name__ == "__main__":
      raise SystemExit(main())
  ```

## Reuse & Deduplication
- Reuse canonical helpers instead of duplicating logic:
  - Detection & metrics: `compute_outlier_mask`, `compute_scan_metrics`, `_scalar_timestamp` in `src/analysis/metrics.py`.
  - Solar geometry: `solar_zenith_angle` in `src/ingestion/crossval_loader.py`.
- Note existing technical debt: `src/visualization/make_snow_stamp.py:detect_positive_spikes()` mirrors `metrics.py` (tested for exact parity in `tests/test_snow_stamp.py`), and `load_config` / `parse_utc_timestamp` / `_display_path` / `_format_size` / `_read_table` are currently duplicated across ingestion, analysis, visualization, and `scripts/run_batch_audit.py`. When cleaning these up, keep numerical outputs and CLI flags identical.

## Testing Expectations
- All tests in `tests/` must be **100% offline**: use `tmp_path`, `monkeypatch`, synthetic `xarray.Dataset` / `pandas.DataFrame` fixtures, and seeded `np.random.default_rng(...)`. Never make live S3, NOAA NGDC HTTP, or EUMETSAT API calls in tests.
- Run `.venv/bin/pytest -q` after any Python edit.
