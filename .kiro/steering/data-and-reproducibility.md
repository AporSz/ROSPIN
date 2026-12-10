---
inclusion: fileMatch
fileMatchPattern:
  - "src/**"
  - "scripts/**"
  - "config/**"
  - "data/**"
---
# Data Handling & Reproducibility Guardrails

## Immutable Baselines (Unless Explicitly Requested)
- Do **not** modify `config/config.yaml` (locked `[-5, 5] x [-110, -100]` ROI, `ABI-L1b-RadF` bands `[13, 2]`, and 5 UTC windows).
- Do **not** overwrite tracked `data/exports/*.csv`, `data/exports/checkpoint2_ingestion_summary.md`, `figures/*.png`, or `docs/paper_draft.md`.
- Never hand-edit files in `data/processed/`, `data/swpc/`, `data/exports/`, or `figures/`.

## Storage & Symlink Handling
- `data/processed` and `data/raw_tmp` are symlinks to `/mnt/drive2/rospin/processed` and `/mnt/drive2/rospin/raw_tmp`.
- When formatting repo-relative paths for display/audits, avoid `Path.resolve()` collapsing symlinks outside `PROJECT_ROOT` unless intended (this is the root cause of the `test_batch_audit_counts_slots_and_renders_checkpoint_summary` failure in `scripts/run_batch_audit.py`).
- Full-disk ABI NetCDFs in `data/raw_tmp/` are temporary and should be cleaned up after cropping.

## ABI NetCDF & Detection Invariants
- Cropped scan schema: 2-D `Rad(y, x)`, 2-D `DQF(y, x)`, scalar UTC coordinate `t`, and ROI/projection attributes, read with `engine="h5netcdf"`.
- Off-disk/fill values (`_FillValue = 4095`, `DQF = -1`, or non-finite) must be excluded:
  - On-disk denominator: `isfinite(Rad) & isfinite(DQF) & (DQF >= 0)`.
  - Outlier detection (`3x3` local-median `>5 sigma_MAD`): runs on `DQF == 0` pixels only (returns `NaN` rate if `<25` eligible pixels); non-`DQF == 0` pixels are filled with the `DQF == 0` median before filtering.
- `C02` nightside gating uses ROI-center solar zenith angle `> 90 deg` (`solar_zenith_angle` in `src/ingestion/crossval_loader.py`).

## Statistical Reproducibility & Planned Improvements
- Use explicit seeds via `np.random.default_rng(random_state)` (`42` is the CLI/export default in `src/analysis/stats.py` and `src/visualization/make_figures.py`).
- Existing lag/bootstrap logic operates on row index (`10 min/row`), which crosses the 730-min `event_2` `C02` daylight gap and two 20-min `event_3` G16 `C13` gaps, and circular-shift p-values only test zero lag. Any statistical improvements should preserve backward-compatible baseline comparison or be clearly separated/tested before altering published exports.
- When authorized to regenerate exports, verify consistency with `.venv/bin/python -m scripts.verify_publication`.
