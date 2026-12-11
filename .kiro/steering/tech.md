# Technical Stack, Commands & Environment

## Environment & Dependencies
- **Python:** `3.14.10` in `.venv/` (always invoke `.venv/bin/python` and `.venv/bin/pytest`).
- **Dependencies:** `requirements.txt` (19 packages: `boto3`, `botocore`, `xarray`, `netCDF4`, `h5netcdf`, `h5py`, `numpy`, `scipy`, `pyproj`, `pandas`, `pyarrow`, `matplotlib`, `pyyaml`, `python-dotenv`, `requests`, `eumdac`, `satpy`, `jupyter`, `pytest`).
- **Review constraints:** `constraints-review.txt` records direct versions from the Windows CPython `3.14.5` review.
- **Tooling policy:** No linters, formatters, type checkers, or CI workflows exist; do not add new dependencies, linters, or hooks unless explicitly requested.
- **Credentials:** GOES S3 and NOAA NGDC SWPC endpoints are public/anonymous. `.env` (see `.env.example`) is only needed for the frozen optional EUMETSAT diagnostic.

## Verification & Test Commands
- **Run unit/pipeline tests (offline):**
  ```bash
  .venv/bin/pytest -q
  ```
  - **Known pre-existing failure (`42 passed, 1 failed`):** `tests/test_crossval_audit.py::test_batch_audit_counts_slots_and_renders_checkpoint_summary` fails on this host because `data/processed` is a symlink to `/mnt/drive2/rospin/processed`, causing `scripts/run_batch_audit.py:_display_path()` (`path.resolve()`) to emit the absolute path instead of `data/processed`.
- **Verify paper tables against tracked exports (offline):**
  ```bash
  .venv/bin/python -m scripts.verify_publication
  ```
- **Verify paper tables + recompute stats against SWPC flux Parquet:**
  ```bash
  .venv/bin/python -m scripts.verify_publication --flux data/swpc/goes16_swpc_flux.parquet
  ```

## Pipeline Entrypoints (Run Only When Authorized)
- **GOES ABI ingestion:** `.venv/bin/python -m src.ingestion.goes_downloader --event <event>` (`--bucket noaa-goes18` for G18, `--max-scans 3` for smoke runs)
- **G16/G18 pairing & spatial overlap:** `.venv/bin/python -m src.ingestion.align_goes_crossval --all-events`
- **Aligned scan QC:** `.venv/bin/python -m src.ingestion.crossval_loader --event <event>`
- **SWPC XRS/SGPS flux & integral check:** `.venv/bin/python -m src.ingestion.fetch_swpc_flux` (or `--validate-existing`)
- **Scan metrics export:** `.venv/bin/python -m src.analysis.metrics`
- **Statistical summary:** `.venv/bin/python -m src.analysis.stats`
- **Figures (prefer `--output-dir` temp path if testing without overwriting `figures/`):**
  - `.venv/bin/python -m src.visualization.make_figures --output-dir <tmp_dir>`
  - `.venv/bin/python -m src.visualization.make_snow_stamp --output <tmp_png>`
- **Multi-event audit:** `.venv/bin/python scripts/run_batch_audit.py --include-g18`
