# Dr. Equator publication review

## Current status on 6 December 2026

The [paper](docs/paper_draft.md), [methods](docs/methods.md), four figures
and [speaker guide](docs/deck_storyboard.md) now describe the same analysis.
The [README](README.md#verify-the-december-6-paper-from-a-clean-checkout)
includes offline and NOAA-backed checks. The historical checklist below
records the original review and includes items that have since been completed.

The publication review used the existing Windows Python 3.14.5 environment
with a clean source copy. All 30 tests passed. The four plots regenerated
from tracked CSVs and the May 10–11 flux records matched the published PNGs
byte for byte. A separate ten-day NOAA download reproduced all 20 peak values
and timestamps and all 48 summary rows from the 1,726 saved scan metrics.
This check did not repeat full-disk image ingestion or detector calibration.

| Remaining decision or action | Why it matters |
|---|---|
| Rehearse the handoffs with all three presenters. | The guide allocates 20 minutes and includes questions for practice. |
| Decide whether to reprocess Event 1 at 105°W. | The current comparison uses a different region on May 10–11. |
| Preserve time gaps and repeat the lag search inside each permutation before interpreting a peak. | The exported p-values test zero lag. Row offsets cross gaps in Event 2 C02 and Event 3 C13. |
| Independently validate proton reconstruction and match synthetic detections to injection locations. | Reproducing the analysis cannot establish physical flux accuracy or detection recall. |
| Review any new analysis with the team before tagging a release. | A revised crop or inference method changes the results cited in the paper and slides. |

## Historical pre-freeze audit

Initial audit date: 2026-12-05  
Remediation verification: 2026-12-06  
Initial test result: **22 passed in 3.64s**  
Test result at PR #14: **28 passed** (`.venv/bin/python -m pytest -q`)

## 1. Executive Readiness Verdict

**Updated verdict: the implemented pipeline now runs end-to-end over the available data, but the dataset is not unconditionally freeze-ready until the remaining scientific/data caveats below are accepted and recorded.**

The final production run generated 1,726 per-scan metric rows for all five configured events, 48 statistical summaries, four publication figures, the SWPC archive, and a configured-event ingestion audit. The full test suite passes (**28 passed**). Temporary raw downloads were cleaned. Control-flare G16 now has 144/144 scans in both bands; the batch audit dynamically includes it.

Remaining caveats that must accompany any reproducibility run or freeze decision:

- NOAA exposed only 142 event-3 C13 scans. The missing cadences were confirmed on retry as `2024-06-08T05:10Z` and `2024-06-08T09:10Z`; treat these as documented unavailable observations, not imputed data.
- Event-1 G16/G18 products retain ROI `[-5,5] × [-95,-85]`, while the current config and other event products use `[-5,5] × [-110,-100]`. The metrics export and ingestion audit now expose this mismatch, but the historical data have not been re-cropped or scientifically reconciled.
- GOES-18 coverage exists for event-1 only. Per the selected scope, other configured windows and the control use G16; the export includes every available satellite/band, not a complete event-by-satellite Cartesian product.
- Proton thresholds are reconstructed estimates from SGPS differential channels plus the measured `>500 MeV` integral channel. This correction is documented, but the interpolation/extrapolation assumptions still need scientific sign-off before interpreting effect sizes as measured integral flux.

The original findings and checklist below preserve the pre-remediation audit. Their updated disposition is summarized next.

## Remediation Follow-up (2026-12-06)

| Original finding | Updated status |
|---|---|
| **98, 96, 72:** statistics, figures, and metrics ingestion/export | Implemented and exercised with production data. `data/exports/all_events_metrics.parquet` has 1,726 rows; `data/exports/stats_summary.csv` has 48 summaries; four PNG figures were generated under `figures/`. |
| **92:** SWPC archive absent | Resolved operationally. `data/swpc/goes16_swpc_flux.parquet` now contains 14,400 one-minute rows spanning 2024-05-01 through 2024-06-09. It has 574/580 missing XRS values and 9 missing `proton_gt10` values; the other required proton channels are complete. |
| **88:** control/event coverage | Control-flare G16 C02/C13 are 144/144 and included by the config-driven batch audit. Event-3 C13 remains 142/144 after retry; the two unavailable timestamps above are recorded in the audit. |
| **86:** ROI provenance | Silent mismatch is resolved, not the historical ROI difference: `ingestion_audit.csv` marks event-1 G16/G18 as not matching config, and metrics retain the exact stored bounds. Decide before publication whether the historical event-1 comparison is scientifically comparable or must be re-cropped. |
| **82, 78:** nightside and DQF semantics | C02 labels use SZA at the stored ROI center; `rad_std` remains diagnostic. Both metrics and cross-validation use the finite-Rad/finite-DQF/`DQF >= 0` on-disk denominator. |
| **80:** platform geometry | Projection longitude and ROI-center view zenith are exported per scan. This makes platform geometry inspectable, but does not by itself control all sensor/footprint response differences or supply GOES-18 data for every event. |
| **76:** SWPC proton calculation | Sensor-specific bounds and the `>500 MeV` integral channel are now handled and documented in `docs/methods.md`. Treat reconstructed thresholds as estimates pending independent scientific validation. |
| **68:** batch-audit coverage | Event names are read from config; the final audit covers all five events and records ROI provenance and missing cadences. |
| **58, 50:** run instructions and exploration notebook | README now lists the pipeline commands; the notebook selects an existing processed scan and has no TODO placeholder. |
| **38, 8:** pipeline tests/entrypoints | Added statistics and offline end-to-end tests, including timestamp-unit normalization; final full suite passes. Production metrics → stats → figures → batch-audit commands all completed. |

Final production verification:

- `.venv/bin/python -m src.ingestion.fetch_swpc_flux` — succeeded for all 10 configured UTC dates.
- `.venv/bin/python -m src.analysis.metrics` — exported 1,726 rows across `baseline`, `control_flare`, `event_1`, `event_2`, and `event_3`.
- `.venv/bin/python -m src.analysis.stats` — wrote 48 summaries with finite circular-shift p-values.
- `.venv/bin/python -m src.visualization.make_figures` — generated all four expected figures.
- `.venv/bin/python scripts/run_batch_audit.py` — completed; event-3 C13 remains the sole G16 cadence gap and event-1 ROI mismatch is explicit.
- `.venv/bin/python -m pytest -q` — **28 passed**; `git diff --check` and Python `compileall` passed.
- `data/raw_tmp/` contains only `.gitkeep` after ingestion.

## 2. Missing Project Deliverables (Must-Do Before Freeze)

### Config & Data

- [ ] **Add or explicitly freeze `control_flare` to the reproducible batch contract**  
  Target: [`config/config.yaml`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/config/config.yaml:15), [`scripts/run_batch_audit.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/scripts/run_batch_audit.py:23), [`data/processed/`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/data/processed/)  
  Acceptance: `control_flare` is included in batch ingestion/audit and `data/processed/control_flare/G16/{C02,C13}` contains 144/144 expected scans or the plan is explicitly cut to 4 supported windows and all references updated.

- [ ] **Close event-3 C13 cadence gap**  
  Target: [`data/processed/event_3/G16/C13/`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/data/processed/event_3/G16/C13/)  
  Acceptance: C13 has all 144 scans for `2024-06-08T00:00:00Z` through `2024-06-09T18:00:00Z` (slot end rule is consistent), or the missing timestamps `05:10Z` and `09:10Z` are documented as an approved analysis exclusion.

- [ ] **Resolve the event-1 ROI drift**  
  Target: [`config/config.yaml`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/config/config.yaml:9), [`scripts/run_batch_audit.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/scripts/run_batch_audit.py:254), existing event-1 NetCDF metadata  
  Acceptance: one ROI is authoritative. Existing event-1 files, alignment provenance, report text, README, docs, and paper all name the same `[-95,-85]` or `[-110,-100]` ROI.

- [ ] **Create and commit a reproducible data-manifest**  
  Target: `data/` contents and a freeze manifest (e.g. `data/manifest.csv` or export alongside it)  
  Acceptance: list event/satellite/band file count, first/last timestamp, size, checksum, and missing-cadence status for every processed NetCDF.

### Ingestion & SWPC

- [ ] **Fetch and export SWPC X-ray and proton archives**  
  Target: [`src/ingestion/fetch_swpc_flux.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/fetch_swpc_flux.py:169), [`data/swpc/`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/data/swpc/)  
  Acceptance: `goes16_swpc_flux.parquet` exists, covers every configured UTC day, has `time`, `xrsa_flux`, `xrsb_flux`, `xrsb_flag`, `proton_gt10`, `proton_gt50`, `proton_gt100`, and is regenerated by a clean CLI run.

- [ ] **Add end-to-end ingestion validation to the README**  
  Target: [`README.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/README.md:35), [`scripts/run_batch_audit.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/scripts/run_batch_audit.py:286)  
  Acceptance: one ordered command sequence recreates GOES, SWPC, alignment, QC, metrics, statistics, and figures outputs from a clean clone, with network/API prerequisites stated.

- [ ] **Complete the GOES-to-metrics NetCDF handoff contract**  
  Target: [`src/ingestion/goes_downloader.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/goes_downloader.py:275), [`src/analysis/metrics.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/metrics.py:85)  
  Acceptance: `process_abi_dataset` can open actual cropped files, aggregate all scans for an event, emit a stable CSV/Parquet schema, and is covered by a test using the repository's scalar-`t`/2-D `Rad` schema.

### Analysis & Statistics

- [ ] **Implement lag cross-correlation**  
  Target: [`src/analysis/stats.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/stats.py:6)  
  Acceptance: aligned-time handling, configurable positive/negative lags, pairwise finite-data handling, normalization, and tests for known lags and missing values.

- [ ] **Implement moving/block bootstrap and circular-shift permutation tests**  
  Target: [`src/analysis/stats.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/stats.py:16)  
  Acceptance: reproducible RNG, configurable block length, stationary/block coverage checks, confidence intervals or empirical p-values, no i.i.d. shuffle implementation masquerading as autocorrelation-safe inference.

- [ ] **Implement and export detector-metric time series**  
  Target: [`src/analysis/metrics.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/metrics.py:7)  
  Acceptance: all event/band/satellite directories are processed into one schema that includes time, satellite, band, DQF counts/fractions, MAD noise, outlier count/rate, and nightside status.

- [ ] **Correct nightside classification and viewing-angle controls**  
  Target: [`src/analysis/metrics.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/metrics.py:100), [`config/config.yaml`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/config/config.yaml:9), [`docs/methods.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/methods.md:31)  
  Acceptance: C02 nightside status is based on UTC plus solar geometry/satellite viewing geometry or a precomputed valid-day/night mask, and G16/G18 viewing-angle differences are reported rather than assumed symmetric.

### Visualization & Notebooks

- [ ] **Implement publication figure generation**  
  Target: [`src/visualization/make_figures.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/visualization/make_figures.py:6)  
  Acceptance: `make_figures()` reads stable metric/SWPC/alignments exports, writes the four numbered assets described in [`docs/paper_draft.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/paper_draft.md:74), validates required columns, and creates an output directory safely.

- [ ] **Complete the exploration notebook**  
  Target: [`notebooks/01_explore_goes_scan.ipynb`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/notebooks/01_explore_goes_scan.ipynb:52)  
  Acceptance: remove the TODO, use an existing `data/processed/.../*.nc` file by default or a CLI variable with a clear missing-file error, and show DQF/fill/radiance summaries plus fill/off-disk handling.

- [ ] **Add generated figures and an explicit figure manifest**  
  Target: `figures/` or the freeze-selected output directory, plus [`src/visualization/plot_style.mplstyle`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/visualization/plot_style.mplstyle:1)  
  Acceptance: all claimed figures exist as PNG/SVG/PDF plus machine-readable data used to draw them; style loading is only one step in a reproducible CLI.

### Tests & Docs

- [ ] **Add integration tests for actual processed schemas and full CLI paths**  
  Target: [`tests/`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/tests/)  
  Acceptance: tests cover actual cropped NetCDF shape/schema, SWPC export/merge, metrics-to-export, statistics, figure generation, batch audit, and at least one clean temporary-workspace end-to-end smoke run.

- [ ] **Replace draft/placeholder numbers and claims with actual freeze results**  
  Targets: [`docs/paper_draft.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/paper_draft.md:6), [`docs/deck_storyboard.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/deck_storyboard.md:1), [`README.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/README.md:100), [`docs/methods.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/methods.md:88)  
  Acceptance: remove locked placeholders, every percentage/p-value/lag/table entry is generated from a stored export, and all EUMETSAT/GOES pivot statements match the actual data and ROI.

## 3. Ranked Critical Findings (Severity 0-100)

### [Severity: 98/100] Core metric-to-statistics-to-figure pipeline is not implemented
- **Location:** [`src/analysis/stats.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/stats.py:6) (lines 6-37); [`src/visualization/make_figures.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/visualization/make_figures.py:6) (lines 6-11)
- **Category:** `Missing Deliverable`
- **Critique:** All three statistical functions and `make_figures()` are stubs. The draft, methods, deck, and paper claim lag, block-bootstrap, permutation, and numbered figure results that cannot be computed or rendered. This invalidates the planned result sections and prevents a freeze-quality run.
- **Concrete Fix:** Implement the statistics and figure modules, define stable CSV/Parquet schemas, add deterministic CLI entrypoints, and generate each claimed export/figure from a clean run before freezing.

### [Severity: 96/100] The metrics module cannot ingest the repository's actual cropped NetCDF schema
- **Location:** [`src/analysis/metrics.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/metrics.py:85) (lines 85-116); [`src/ingestion/goes_downloader.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/goes_downloader.py:275) (lines 275-304)
- **Category:** `Bug / Edge Case`
- **Critique:** `process_abi_dataset()` expects `ds["time"]` and 3-D `Rad.isel(time=idx)`, but each actual cropped scan is a 2-D `Rad(y,x)`/`DQF(y,x)` dataset with scalar `t`, not `time`. Calling the only multi-scan metrics function against repository data will fail. There is also no metrics CLI or export of event time series.
- **Concrete Fix:** Normalize the ingested contract explicitly. Either add a `time` dimension to cropped products and process a 3-D batch, or rewrite `process_abi_dataset` for scalar `t` single scans and add a caller that discovers/writes all event/satellite/band scans.

### [Severity: 92/100] SWPC ground-truth archive is absent
- **Location:** [`data/swpc/`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/data/swpc/) (directory contains only `.gitkeep`); [`src/ingestion/fetch_swpc_flux.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/fetch_swpc_flux.py:208) (lines 208-245)
- **Category:** `Missing Deliverable`
- **Critique:** No XRS/SGPS NetCDF or merged parquet exists, so no time-series predictor analysis or event/paper numbers can be reproduced from checked-out data. The script is network-dependent and is not included in a verified clean-run workflow.
- **Concrete Fix:** Run the SWPC CLI for all configured dates, retain or regenerate a documented stable archive, export the merged Parquet, and add a network-off test or fixture that proves the merge schema.

### [Severity: 88/100] Required negative-control and event coverage is incomplete
- **Location:** [`config/config.yaml`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/config/config.yaml:15) (lines 15-38); [`scripts/run_batch_audit.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/scripts/run_batch_audit.py:23) (lines 23-24); [`data/processed/`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/data/processed/)
- **Category:** `Missing Deliverable`
- **Critique:** `control_flare` is configured but absent from processed data and omitted from `EVENT_NAMES`, so it is neither delivered nor audited. Event-3 has 142/144 C13 scans instead of 144/144. The five-window controlled design stated throughout the docs is therefore not complete.
- **Concrete Fix:** Add `control_flare` to the audit list and ingest it from G16 (and G18 if scientifically required), close or explicitly exclude the two missing event-3 C13 timestamps, and update all summaries to match the final event set.

### [Severity: 86/100] Event-1 cross-validation data and current config use different ROIs
- **Location:** [`config/config.yaml`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/config/config.yaml:9) (lines 9-13); existing event-1 G16/G18 NetCDF metadata at [`data/processed/event_1/`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/data/processed/event_1/); [`scripts/run_batch_audit.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/scripts/run_batch_audit.py:254) (lines 254-277)
- **Category:** `Reproducibility`
- **Critique:** Existing event-1 files record `[-95,-85]`, but current `config.yaml` records `[-110,-100]`. The summary report explicitly distinguishes historical and current ROIs, but this is an uncontrolled provenance split. A fresh rerun would overwrite the scientific footprint while alignment and docs can silently describe the wrong region.
- **Concrete Fix:** Freeze one ROI, re-ingest event-1 for G16/G18 if it changes, add ROI metadata/checksums to exports, and make the batch report fail rather than mix historical and current windows.

### [Severity: 82/100] The C02 nightside guard is not scientifically adequate
- **Location:** [`src/analysis/metrics.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/metrics.py:100) (lines 100-104); [`docs/methods.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/methods.md:31) (lines 31-37)
- **Category:** `Scientific Rigor`
- **Critique:** The guard infers nighttime solely from `std(rad[DQF==0]) < 2.5`. A spatially uniform cloud-free or low-contrast daytime scene can pass, while a nightside scene with heterogeneous ocean or instrument noise can fail. It does not use local solar zenith or treat GOES-16/G18 viewing geometry. This can create label and data-selection bias.
- **Concrete Fix:** Calculate solar zenith from scan time and a geographic/grid mask or use exact geospatial coordinates, independently classify C02 day/night, and report C02 satellite-specific angular/illumination controls. Keep the std threshold only as a diagnostic, never as the primary night label.

### [Severity: 80/100] GOES-16 vs. GOES-18 viewing-angle differences are not modeled
- **Location:** [`src/ingestion/align_goes_crossval.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/align_goes_crossval.py:59) (lines 59-115); [`docs/methods.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/methods.md:51) (lines 51-56)
- **Category:** `Scientific Rigor`
- **Critique:** Files are paired only in timestamp and fixed-grid crop bounds. Their differing geostationary longitudes, projection origins, sensor response, and pixel footprints are not explicitly modeled or used as covariates. A nominal symmetric ROI does not prove equivalent geometry or scene sampling.
- **Concrete Fix:** Export satellite projection metadata and viewing geometry for each paired ROI, match or tabulate zenith/azimuth and native footprint overlap, normalize radiometric differences where justified, and stratify or model platform effects instead of assuming independent simultaneous observations.

### [Severity: 78/100] Cross-validation QC DQF fraction uses invalid denominator semantics
- **Location:** [`src/ingestion/crossval_loader.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/crossval_loader.py:124) (lines 124-132)
- **Category:** `Bug / Edge Case`
- **Critique:** `dqf0_fraction` divides DQF==0 by all finite DQF values, but includes negative finite values and has no finite-Rad joint mask. A `-1` fill, DQF NaN, or Rad NaN should not be counted as on-disk good pixel. The export can therefore misstate DQF quality and cross-satellite comparability.
- **Concrete Fix:** Define on-disk as `Rad` finite and `DQF` finite and `DQF >= 0`; require a denominator `N_on_disk`, and separately export off-disk/fill counts. Denominator and numerator must match the metric contract in `metrics.py` and docs.

### [Severity: 76/100] SWPC integral proton reconstruction has unit and integration edge risks
- **Location:** [`src/ingestion/fetch_swpc_flux.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/fetch_swpc_flux.py:119) (lines 119-159)
- **Category:** `Scientific Rigor`
- **Critique:** `_get_1d_channel_array` selects the first non-channel dimension, which may silently choose the wrong telescope or time slice if real datasets have ordering/multiplicity. Integral and differential units are inferred heuristically, and `delta_e`/`gt100` addition can double-count or mismatch actual NOAA channel bins. Negative sentinel handling is broad (`all negative to NaN`) and may hide a valid signed variable.
- **Concrete Fix:** Validate actual dimensions, units, telescope names, and channel edges against one real NetCDF for each product; prohibit ambiguous dimensions and unit mismatches; derive integral bins with an explicitly documented energy integration formula and unit tests for 10/50/100-MeV boundaries.

### [Severity: 72/100] No metrics export or clean multi-event analysis runner exists
- **Location:** [`src/analysis/metrics.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/metrics.py:7) (lines 7-82); [`README.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/README.md:93) (lines 93-103)
- **Category:** `Reproducibility`
- **Critique:** The repository has ingestion and QC but no CLI or output contract to apply `compute_scan_metrics`/`process_abi_dataset` across 1,438 processed files and merge with SWPC. The README's data-flow diagram promises an analysis stage that no script invokes.
- **Concrete Fix:** Add a metrics CLI and stable export. Include event, satellite, band, time, DQF, MAD, outlier, nightside, and provenance columns; have the batch runner invoke or validate it.

### [Severity: 68/100] The batch audit is incomplete and may claim scientifically complete windows incorrectly
- **Location:** [`scripts/run_batch_audit.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/scripts/run_batch_audit.py:23) (lines 23-24); [`scripts/run_batch_audit.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/scripts/run_batch_audit.py:109) (lines 109-160); [`scripts/run_batch_audit.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/scripts/run_batch_audit.py:260) (lines 260-277)
- **Category:** `Bug / Edge Case`
- **Critique:** It audits event-1/2/3/baseline, omits configured `control_flare`, and can render `complete` from G16/G18 presence without validating Rad/DQF variables or file readability. It also hardcodes 144-pair alignment validation and a Trigger-C narrative in a general report.
- **Concrete Fix:** Build event/satellite lists from config plus explicit required event list, validate NetCDF variables and schema, and make alignment/report thresholds configurable or fail clearly instead of embedding narrative-specific constants.

### [Severity: 62/100] Dependencies are not pinned or environment/runtime is unspecified
- **Location:** [`requirements.txt`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/requirements.txt:1) (lines 1-18); [`README.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/README.md:20) (lines 20-27)
- **Category:** `Reproducibility`
- **Critique:** All dependencies are unbounded names. `requirements.txt` also bundles heavy and optional packages (EUMETSAT/Satpy/Jupyter) without separate core/dev extras or platform constraints. It does not pin Python or xarray/h5netcdf versions, so fresh installs can change NetCDF engines or API behavior.
- **Concrete Fix:** Pin a tested Python version and compatible lock/constraints file, split optional EUMETSAT/Satpy/Jupyter dependencies if needed, and verify installation and tests in the reported clean environment.

### [Severity: 58/100] Reproduction instructions omit the core SWPC/statistics/figure pipeline
- **Location:** [`README.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/README.md:35) (lines 35-103)
- **Category:** `Documentation`
- **Critique:** The setup and ingestion sections cover GOES, cross-validation, EUMETSAT, and batch audit, but there are no commands for the SWPC fetcher, metrics processing, stats, or figure generation. Readers cannot reproduce the project's advertised scientific results.
- **Concrete Fix:** Add one ordered, copy/paste clean-run sequence and document network dependencies, credentials, expected output files, and zero-data/failure behavior.

### [Severity: 54/100] The metrics MAD implementation may distort scene residuals
- **Location:** [`src/analysis/metrics.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/metrics.py:52) (lines 52-67)
- **Category:** `Scientific Rigor`
- **Critique:** Masked pixels are replaced by a scene median before median filtering, and residual MAD is computed from good pixels only. This can suppress real gradients or inject edge behavior. The comment labels residual differences as two-sided while the implementation counts positive spikes only; this is internally inconsistent. Filtering and threshold calculations are not spatially blocked or band/satellite calibrated.
- **Concrete Fix:** Clarify positive-only as intended or implement and test a symmetric threshold consistently, use per-valid-neighbor median filtering with sparse masked data, report residual distribution diagnostics, and assess gradient/edge false positives and MAD bias.

### [Severity: 50/100] The exploration notebook points to a nonexistent file and stops at TODO
- **Location:** [`notebooks/01_explore_goes_scan.ipynb`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/notebooks/01_explore_goes_scan.ipynb:18) (lines 18-28); lines 52-53
- **Category:** `Missing Deliverable`
- **Critique:** `scan_path` defaults to `data/raw_tmp/example_abi_scan.nc`, which does not exist. The final cells contain only a TODO and do not summarize DQF or fill values. An execution of the notebook from checkout cannot inspect a real scan.
- **Concrete Fix:** Use a manifest or glob to select an existing event scan, assert required variables, use decoded/mask-and-scale and raw-sentinel diagnostics explicitly, and remove TODO cells.

### [Severity: 46/100] Publication draft and deck contain unverified results and placeholder assets
- **Location:** [`docs/paper_draft.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/paper_draft.md:6) (lines 6-19); [`docs/paper_draft.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/paper_draft.md:74) (lines 74-109); [`docs/deck_storyboard.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/docs/deck_storyboard.md:51) (lines 51-88)
- **Category:** `Documentation`
- **Critique:** The draft claims specific flux peaks, recovery, and figures, while the data used to reproduce them is absent and the result modules are stubs. The deck also references figures 2-4 that do not exist. Such claims are not freeze-quality evidence.
- **Concrete Fix:** Split verified results from placeholders, generate every reported number from stored exports, and remove or label any unexecuted analysis/asset as future work.

### [Severity: 42/100] The README includes scientifically and operationally misleading baseline claims
- **Location:** [`README.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/README.md:107) (lines 107-113)
- **Category:** `Documentation`
- **Critique:** The README presents the method and $>5\sigma$ threshold as established, but processed exports and metric time series do not exist. It also describes all 2024 windows as complete when event-3 C13 and `control_flare` are incomplete.
- **Concrete Fix:** Mark `scaffold` status until metrics/statistics outputs exist, and add an exact delivered-data/implemented-feature table.

### [Severity: 38/100] Test coverage does not cover stubs or actual end-to-end data
- **Location:** [`tests/test_metrics.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/tests/test_metrics.py:1) (entire file); [`tests/test_crossval_audit.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/tests/test_crossval_audit.py:1) (entire file); no tests exist for `stats.py` or `make_figures.py`
- **Category:** `Testing`
- **Critique:** All 22 tests pass, but pass/fail is dominated by synthetic arrays and placeholder crossval data. There are no tests that call `stats.py` or `make_figures.py`, no test for actual processed NetCDF schema, no SWPC real-merge test, and no clean-run integration test.
- **Concrete Fix:** Add one integration test for each implementation; add actual single-scan fixture tests and temporary-workspace CLI tests; fail on unimplemented public functions.

### [Severity: 34/100] EUMETSAT diagnostic is retained rather than reproducibly cleaned
- **Location:** [`src/ingestion/eumetsat_client.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/eumetsat_client.py:155) (lines 155-190); [`README.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/README.md:80) (lines 80-91)
- **Category:** `Bug / Edge Case`
- **Critique:** The script deliberately retains downloaded ZIP/extracted files in `data/raw_tmp/`, but cleanup guarantees are not equivalent to GOES temp cleanup. Large failed/partial downloads can remain and the README explicitly allows retention, creating different behavior and storage drift.
- **Concrete Fix:** Separate cache and disposable temp directories, use atomic `.part` downloads, implement `finally` cleanup for failed/retained temp data according to an explicit flag, and document/manifest retained products.

### [Severity: 30/100] GOES cleanup only verifies `.nc` leftovers and leaves partial temp products possible
- **Location:** [`src/ingestion/goes_downloader.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/goes_downloader.py:308) (lines 308-370); [`src/ingestion/goes_downloader.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/goes_downloader.py:390) (lines 390-403)
- **Category:** `Bug / Edge Case`
- **Critique:** `finally` removes the known raw path and output temp, but stale `.nc.tmp`, named-temp files from prior crashes, or non-`.nc` downloads are not centrally cleaned. The audit reports only `raw_tmp/*.nc`; process interruption can leave partial products.
- **Concrete Fix:** Use a per-run temporary directory under `raw_tmp` and remove it recursively in `finally` (with targeted path validation), and audit all temp prefixes/extensions plus `.part`/`.tmp`.

### [Severity: 26/100] Processed NetCDF data have no time dimension at the product level
- **Location:** [`src/ingestion/goes_downloader.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/ingestion/goes_downloader.py:289) (lines 289-304); actual outputs in [`data/processed/baseline/G16/C02/`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/data/processed/baseline/G16/C02/)
- **Category:** `Schema Consistency`
- **Critique:** Cropped files store scalar `t` and filename/start-time in separate metadata; arrays are 2-D. The metrics API expects a `time` dimension, and there is no explicit per-scan schema document. This is a key source of ingestion/analysis mismatch.
- **Concrete Fix:** Document and test a formal on-disk product contract. Prefer a scalar `t`/2-D arrays with explicit provenance or add `time` as a 1-D coordinate with `Rad(time,y,x)` consistently and update the crossval loader.

### [Severity: 20/100] Current README and code comments contain scaffold terminology drift
- **Location:** [`README.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/README.md:15) (lines 15-18); [`src/analysis/stats.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/analysis/stats.py:1) (line 1); [`src/visualization/make_figures.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/src/visualization/make_figures.py:1) (line 1)
- **Category:** `Documentation`
- **Critique:** The repository calls components scaffolds and stubs, while the README/methods/paper communicate them as implemented. This prevents contributors from knowing which code is production-ready.
- **Concrete Fix:** Add implementation status to README and module docstrings; mark stubs not ready for analysis and gate imports/CLI with explicit unavailable-feature errors.

### [Severity: 16/100] `.gitignore` does not protect generated data from accidental partial commits consistently
- **Location:** [`.gitignore`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/.gitignore:14) (lines 14-17)
- **Category:** `Bug / Edge Case`
- **Critique:** `data/*` ignores files but allows directories and `.gitkeep`; tracked exports remain. It does not ignore generic temporary suffixes or raw EUMETSAT ZIP/NRT products. An interrupted or manual download can add large unplanned artifacts.
- **Concrete Fix:** Add explicit ignores for `data/raw_tmp/*`, `data/swpc/*` except `.gitkeep`, `*.zip`, `*.part`, `*.tmp`, and keep only documented freeze artifacts under `data/exports/` via a manifest/allowlist.

### [Severity: 12/100] The style test is not a publication asset test
- **Location:** [`tests/test_plot_style.py`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/tests/test_plot_style.py:18) (lines 18-54)
- **Category:** `Testing`
- **Critique:** It proves the `.mplstyle` loads and a smoke figure renders, but it cannot catch missing figure modules, wrong data mappings, unlabeled axes, or mismatch with the claimed numbered assets.
- **Concrete Fix:** Once figure generation exists, test required output names, file dimensions/size, required labels/caption metadata, and that exports used to plot are the exact freeze exports.

### [Severity: 8/100] No test verifies README command entrypoints
- **Location:** [`README.md`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/README.md:40) (lines 40-91); [`tests/`](/home/apor/Documents/My_Things/projects/Rospin/ROSPIN/tests/)
- **Category:** `Testing`
- **Critique:** CLI examples can drift from module behavior. There is no smoke test that executes `--help` or each documented command in a temporary directory.
- **Concrete Fix:** Add CLI `--help` tests and a documented command smoke test in CI or before freeze.

## 4. Recommended Execution Order for Dec 6-7

1. **Freeze the scientific/data contract**
   - Decide and write one authoritative event set: include `control_flare` or explicitly cut it.
   - Choose one event-1 ROI and re-ingest G16/G18 only if needed.
   - Close event-3 C13 gaps or record a two-slot approved exclusion.
   - Define one formal NetCDF and metric export schema.

2. **Restore or stop the data pipeline before scientific claims**
   - Fix `process_abi_dataset` to match scalar `t`/2-D cropped NetCDF files.
   - Implement an actual metrics CLI and emit metric exports for all delivered windows/bands/satellites.
   - Fetch SWPC and validate real NetCDF dimensions, units, and channel edges; commit a checksum manifest or clearly identify network-fetched data.

3. **Implement the statistical core**
   - Add lag cross-correlation first.
   - Add moving block/bootstrap and circular-shift permutation with fixed RNGs and tests.
   - Add finite-pair handling and export peak lag/p-values/CIs.

4. **Implement and validate figure generation**
   - Add `make_figures()` and its CLI, using only frozen metric/SWPC/manifest exports.
   - Generate and inspect the four numbered assets before updating paper/deck text.

5. **Fix scientific edge cases**
   - Replace the arbitrary C02 std-night gate with a solar-geometry/night mask.
   - Model/export G16/G18 projection, zenith, footprint overlap, and platform effect.
   - Correct QC DQF denominators to joint finite Rad plus on-disk DQF >=0.

6. **Complete automation and clean-run verification**
   - Pin or lock the environment.
   - Add a one-command end-to-end runner or a documented ordered sequence.
   - Add temporary-workspace integration tests for metrics, SWPC merge, stats, figures, and batch audit.

7. **Repair docs only after outputs exist**
   - Replace draft placeholders and claimed numbers.
   - Synchronize README, methods, paper, deck, config, and export manifests.
   - Complete notebook TODO and remove nonexistent default scan assumptions.

8. **Run final freeze gates**
   - `.venv/bin/python -m pytest -q`
   - Fresh clone or clean virtual environment from the lock/requirements.
   - Run the complete ordered pipeline.
   - Verify every generated artifact against the manifest and `git status`.
   - Record one final audit summary, tag the release, and freeze.
