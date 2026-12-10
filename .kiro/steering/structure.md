# Repository Structure & Placement Rules

## Directory Map
- `config/config.yaml` — Single source of truth for GOES buckets (`noaa-goes16`, `noaa-goes18`), `ABI-L1b-RadF` bands `[13, 2]`, locked ROI (`[-5.0, 5.0]` lat × `[-110.0, -100.0]` lon), 5 UTC event windows, and data directory paths.
- `src/ingestion/` — Data acquisition, alignment, and QC:
  - `goes_downloader.py`: anonymous S3 download, fixed-grid projection crop, temporary cleanup.
  - `align_goes_crossval.py`: nearest-time G16/G18 pairing manifest and `0.05 deg` geographic overlap audit.
  - `crossval_loader.py`: aligned-pair radiance/DQF validation and `solar_zenith_angle()`.
  - `fetch_swpc_flux.py`: NOAA NGDC XRS-B + SGPS differential/integral ingestion and proton reconstruction.
  - `eumetsat_client.py`: frozen optional EUMETSAT `HRSEVIRI` diagnostic.
- `src/analysis/` — Core detection and inference:
  - `metrics.py`: `compute_outlier_mask()`, `compute_scan_metrics()`, `process_abi_dataset()`, `process_event_scans()`.
  - `stats.py`: `compute_lag_crosscorr()`, `block_bootstrap_ci()`, `circular_shift_permutation_test()`, `benjamini_hochberg_qvalues()`, `build_stats_summary()`.
- `src/visualization/` — Publication plotting:
  - `plot_style.mplstyle`: shared Matplotlib style (Okabe–Ito palette, 300 DPI export).
  - `make_figures.py`: Figures 1–4 and empirical spike-recovery curves.
  - `make_snow_stamp.py`: Figure 5 deep-night `C02` visual stamp (`detect_positive_spikes()`).
- `scripts/` — CLI workflows:
  - `run_batch_audit.py`: multi-event GOES ingestion + Checkpoint 2 audit (`ingestion_audit.csv`, `checkpoint2_ingestion_summary.md`).
  - `verify_publication.py`: verifies `docs/paper_draft.md` tables against `data/exports/` and optional flux/recomputed stats.
- `tests/` — Offline pytest suite (`test_*.py`, 43 tests total).
- `docs/` — Manuscript (`paper_draft.md`), methodology (`methods.md`), presentation (`deck_storyboard.md`, `qa_prep.md`, `slides_v1.html`).
- `notebooks/` — Archival/exploratory inspection (`01_explore_goes_scan.ipynb`).
- `data/` — Large/generated data (do not hand-edit):
  - `data/processed/` → symlink to `/mnt/drive2/rospin/processed` (~7.0 GB, 2,878 cropped NetCDFs).
  - `data/raw_tmp/` → symlink to `/mnt/drive2/rospin/raw_tmp` (temporary full-disk staging).
  - `data/swpc/` → cached NOAA `.nc` files + `goes16_swpc_flux.parquet` (~28 MB, git-ignored).
  - `data/exports/` → tracked CSV exports + `checkpoint2_ingestion_summary.md` + untracked `all_events_metrics.parquet` (~1.7 MB).
- `figures/` — Five git-tracked PNGs (`figure_1_*.png` .. `figure_5_*.png`, ~3.7 MB).

## Where New Work Belongs
- **New reusable pipeline/statistical logic:** `src/analysis/`, `src/ingestion/`, or `src/visualization/`.
- **New orchestration/audit CLIs:** `scripts/`.
- **New tests:** `tests/test_<module>.py` (offline, synthetic fixtures).
- **Test/verification outputs:** write to pytest `tmp_path` or a temporary `--output-dir`, never into tracked `figures/` or `data/exports/` unless explicitly asked.
