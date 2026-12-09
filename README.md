# Dr. Equator

Dr. Equator measures bright-pixel outliers in GOES-16/18 ABI imagery and
compares them with GOES-16 X-ray and proton records. EUMETSAT access was
limited to a diagnostic. The [paper](docs/paper_draft.md) and
[speaker guide](docs/deck_storyboard.md) explain the results and limitations.

## Repository layout

- `config/`: project settings, region of interest, bands, and event windows.
- `docs/`: science framing, off-disk masking diagnostics, and metric methodology.
- `data/`: temporary inputs, cropped/processed data, SWPC archives, and exports.
- `notebooks/`: exploratory ABI scan inspection.
- `src/ingestion/`: GOES, SWPC, and EUMETSAT acquisition tools.
- `src/analysis/`: per-scan anomaly metrics and statistical analysis.
- `src/visualization/`: shared plot style and publication-figure generation.
- `tests/`: unit, synthetic-injection, and offline pipeline tests.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

For the direct package versions used in the Windows review with CPython
3.14.5, add `-c constraints-review.txt` to the last command. These constraints
leave transitive dependencies to pip.

The GOES/SWPC pipeline uses public NOAA archives and requires no credentials.
Only the optional EUMETSAT diagnostic needs credentials: copy `.env.example`
to `.env` and set `EUMDAC_USER` and `EUMDAC_PW` (older consumer credentials
are supported as a fallback). Keep `.env` private; it is excluded from Git.
Event windows and the current ROI are in `config/config.yaml`.

## GOES ABI ingestion

Set the event `start`/`end` timestamps and all four `goes.roi_lat_lon` bounds
in `config/config.yaml`, then run:

```bash
python -m src.ingestion.goes_downloader --event event_1
```

The downloader uses anonymous access to the configured public NOAA GOES S3
bucket, crops each configured band to the geographic ROI, and writes compressed
per-scan NetCDF files under `data/processed/<event>/G16/<band>/` (or `G18`).
Existing cropped scans are skipped on subsequent runs. Full-disk downloads
are removed from `data/raw_tmp/` after each scan. For a small run, pass
`--max-scans 3` to process at most three scans per configured band; `--bucket`
can select another configured satellite bucket.

For GOES-16/GOES-18 cross-validation, download both satellites with the same
event configuration, then create the nearest-time pairing manifest:

```bash
python -m src.ingestion.goes_downloader --event event_1 --bucket noaa-goes18
python -m src.ingestion.align_goes_crossval --event event_1
```

The manifest is written to `data/exports/<event>_g16_g18_alignment.csv` and
pairs scans within five minutes by default.

Validate all four scans in each aligned pair and export per-scan radiance and
DQF diagnostics for analysis:

```bash
python -m src.ingestion.crossval_loader --event event_1
```

For a configured multi-event GOES-16 ingestion and Checkpoint 2 audit, run:

```bash
python scripts/run_batch_audit.py
```

Pass `--include-g18` to also ingest GOES-18 for every configured event.
The runner writes `data/exports/ingestion_audit.csv` and
`data/exports/checkpoint2_ingestion_summary.md`.
Event names are loaded from `config/config.yaml`. The audit records configured
and stored ROI bounds so historical scans cropped to an earlier ROI are visible
rather than silently treated as matching the current configuration.

## Verify the December 6 paper from a clean checkout

The current exports contain 2,878 scan metrics, 80 statistics rows and five
PNG figures.
The first command checks the published means, intervals and lag table offline.
The remaining commands retrieve the ten NOAA archive days, check the peaks
and recompute the statistics in a temporary directory. The final command
writes a separate set of plots without changing the published figures.

```bash
python -m scripts.verify_publication
python -m src.ingestion.fetch_swpc_flux --out-dir data/swpc/paper-check
python -m scripts.verify_publication --flux data/swpc/paper-check/goes16_swpc_flux.parquet
python -m src.visualization.make_figures --flux data/swpc/paper-check/goes16_swpc_flux.parquet --output-dir data/paper-check/figures
```

Use a clean checkout for the plot command. The figure generator prefers
a local metrics Parquet file when one exists, and falls back to the tracked
`data/exports/empirical_spike_recovery.csv` (without modifying it) when
baseline NetCDF files are absent under `data/processed/`. The verifier always
reads the tracked CSV. Reproducing the published numbers checks consistency
with this pipeline. It cannot validate the physical interpretation of a proton
estimate.

## Fresh acquisition and analysis

Git excludes processed NetCDF and Parquet files. The canonical `data/processed`
symlink points to `/mnt/drive2/rospin/processed`, which contains the promoted
projection-corrected dataset (2,878 scans). A fresh checkout must have the
external volume mounted and the dataset staged at that path, or download the
configured event windows into `data/processed` before analysis. All ten
event/band summaries have full shared geographic support in the configured
`[-5, 5] × [-110, -100]` ROI. The per-scan spatial Jaccard means range from
0.426762 to 0.549567, while coincident-cell fractions range from 0.620506 to
0.959893. These overlaps do not establish that the detections are independent
particle hits; common surface structure and clouds remain possible causes.

The commands below regenerate exports from canonical storage:

```bash
# Align both satellites and export per-scan metrics.
python -m src.ingestion.align_goes_crossval --all-events
python -m src.analysis.metrics

# Join metrics to SWPC flux and calculate lag/bootstrap/permutation summaries.
python -m src.analysis.stats

# Generate publication figures and empirical injection recovery.
python -m src.visualization.make_figures

# Compare reconstructed flux with NOAA's cached official SGPS integral channel.
python -m src.ingestion.fetch_swpc_flux --validate-existing

# Refresh ingestion/storage audit.
python scripts/run_batch_audit.py --include-g18
```

The generated outputs are
[`data/exports/all_events_metrics.csv`](data/exports/all_events_metrics.csv),
`data/exports/all_events_metrics.parquet`,
[`data/exports/stats_summary.csv`](data/exports/stats_summary.csv),
[`data/exports/ingestion_audit.csv`](data/exports/ingestion_audit.csv), and
[`data/exports/empirical_spike_recovery.csv`](data/exports/empirical_spike_recovery.csv),
[`data/exports/swpc_integral_validation.csv`](data/exports/swpc_integral_validation.csv), and
the following generated figures:

- [`figures/figure_1_method_and_injection.png`](figures/figure_1_method_and_injection.png)
- [`figures/figure_2_event1_timeseries.png`](figures/figure_2_event1_timeseries.png)
- [`figures/figure_3_event_comparison.png`](figures/figure_3_event_comparison.png)
- [`figures/figure_4_cross_validation_and_lags.png`](figures/figure_4_cross_validation_and_lags.png)
- [`figures/figure_5_detector_snow_stamp.png`](figures/figure_5_detector_snow_stamp.png)
- [`figures/figure_6_destripe_diagnostic.png`](figures/figure_6_destripe_diagnostic.png)
- [`figures/figure_7_deep_night_and_contrasts.png`](figures/figure_7_deep_night_and_contrasts.png)

## Enhanced diagnostics, GOES-18 SGPS & interactive explorer

Without changing the verified baseline exports (`stats_summary.csv`, `all_events_metrics.csv`) or `scripts/verify_publication.py`, the pipeline also supports spacecraft-matched GOES-18 SGPS proton ingestion, gap-aware deep-night (`SZA >= 105°`) and event-vs-control contrast analysis, opt-in nightside `C02` ADC de-striping, and an offline interactive HTML dashboard:

```bash
# Fetch both GOES-16 and GOES-18 SWPC XRS/SGPS archives and export G16-vs-G18 comparison
python -m src.ingestion.fetch_swpc_flux --satellite both

# Compute gap-aware 144-slot UTC max-lag permutation tests, deep-night C02 tracks, and storm-vs-control CIs
python -m src.analysis.stats --enhanced --metrics data/exports/all_events_metrics.csv --flux data/swpc/goes16_swpc_flux.parquet --g18-flux data/swpc/goes18_swpc_flux.parquet

# Optional nightside C02 sigma-clipped column/row de-striping and Figure 6 diagnostic
python -m src.analysis.metrics --destripe-c02
python -m src.visualization.make_destripe_figure

# Generate Figure 7 and the zero-CDN offline interactive HTML explorer
python -m src.visualization.make_explorer
```

These commands produce:
- [`data/exports/g16_vs_g18_sgps_comparison.csv`](data/exports/g16_vs_g18_sgps_comparison.csv) — GOES-16 vs. GOES-18 XRS/SGPS peak and correlation audit (`r = 0.976–0.987` for 10-day protons, with longitudinal East–West peak differences up to 76 min / 33%).
- [`data/exports/enhanced_stats_summary.csv`](data/exports/enhanced_stats_summary.csv) & [`data/exports/event_contrasts.csv`](data/exports/event_contrasts.csv) — gap-aware UTC max-lag permutation *p*/*q*-values (`SZA >= 105°` deep-night `C02`, `SZA > 90°`, `C13`; total & single-pixel rates) and moving-block bootstrap 95% CIs for `Δ(event − baseline)` and `Δ(event − control_flare)`.
- [`docs/dosimeter_explorer.html`](docs/dosimeter_explorer.html) — standalone offline interactive explorer linked directly from [`docs/slides_v1.html`](docs/slides_v1.html).

Continuous integration ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs `pytest` and `python -m scripts.verify_publication` automatically on every push and pull request.

Figure 1 is an empirical recovery curve from 72 baseline G16 C02 nightside
scans and 144 C13 scans. At +5σ, one-pixel/2×2 recovery is 42.19%/0.12% for
C02 and 30.61%/0.90% for C13; at +8σ it is 100%/100% and 94.99%/87.30%.
Baseline candidate-outlier rates are 220.50 ppm (C02) and 60,474.32 ppm
(C13), not ground-truth false-positive rates. Full trial counts and intervals
are in `data/exports/empirical_spike_recovery.csv`.

Current scan counts are:

| Event | G16 C02 / C13 | G18 C02 / C13 |
| :--- | :---: | :---: |
| `baseline` | 144 / 144 | 144 / 144 |
| `control_flare` | 144 / 144 | 144 / 144 |
| `event_1` | 144 / 144 | 144 / 144 |
| `event_2` | 144 / 144 | 144 / 144 |
| `event_3` | 144 / 142 | 144 / 144 |

The `event_3` G16 C13 scans at `2024-06-08T05:10Z` and `09:10Z` were absent
from the NOAA archive on retry. The 80-row stats export searches -180 to +180
minutes, uses 500 block-bootstrap resamples (block size 6) and 500 circular
shifts (seed 42), and reports group-mean outlier-rate intervals rather than
event-minus-control intervals. Circular-shift p-values and pair counts refer
to zero lag; the smallest p-value is 0.035928, above the 80-test Bonferroni
threshold (0.000625). Twenty-six selected lag peaks reach a search boundary,
and the lag search is descriptive. Benjamini-Hochberg `fdr_q_value` values
adjusted across all 80 zero-lag tests have a minimum of 0.545576; none is below
0.05. Row offsets cross gaps in Event 2 C02 and Event 3 C13.

The corrected spatial comparison has complete shared ROI support for all
matched scans. Mean scan-level spike-rate correlations range from 0.873113 to
0.998646, but geographic outlier masks also overlap substantially (mean
Jaccard 0.426762–0.549567). This does not show that simultaneous detections
are independent focal-plane hits or distinguish them from shared cloud/surface
features. The official `AvgIntProtonFlux` field is NOAA's P11 `>500 MeV` channel, not a
direct `>=10 MeV` channel. The validation export compares it with reconstructed
`proton_gt10` as a broad consistency check, not as like-for-like validation.
Across the cached records the Pearson correlation is -0.0377 and reconstructed
`>10 MeV` is at least the measured `>500 MeV` value for all matched minutes;
this inequality is expected from the integration range and does not establish
accuracy. See the [paper](docs/paper_draft.md) and [methods](docs/methods.md).

The proton thresholds are reconstructed estimates from SGPS differential
channels using sensor-specific energy bounds and the measured `>500 MeV`
channel; they are not direct NOAA `>10`, `>50`, or `>100 MeV` integral
measurements. For the complete generated peak table, intervals, and all 80 lag
results, see [`docs/paper_draft.md`](docs/paper_draft.md).

## EUMETSAT MSG/SEVIRI diagnostic

The one-hour May 2024 diagnostic queries the HRSEVIRI collection, downloads
its first matching product, extracts ZIP bundles, and reports file formats and
channel availability:

```bash
python -m src.ingestion.eumetsat_client
```

By default, downloaded files are retained in `data/raw_tmp/` for inspection.
Use `--start`, `--end`, `--collection`, or `--output-dir` to change the query.

## Data flow

```text
S3 / EUMETSAT -> src/ingestion -> data/processed -> src/analysis
              -> data/exports -> src/visualization
```

The ingestion pipeline crops GOES scans before removing temporary full-disk
downloads. Each processed scan stores 2-D `Rad(y,x)` and `DQF(y,x)` arrays plus
a scalar UTC `t`; the metrics CLI reads this schema and exports per-scan
diagnostics with ROI and projection metadata.

## Methodology

Because NOAA Level-1b ground processing masks off-disk deep-space pixels in
`ABI-L1b-RadF` (`_FillValue = 4095`, `DQF = -1`), Dr. Equator uses a dual-band
open-ocean dark-target strategy combining astronomical nightside `C02` ($0.64\ \mu\text{m}$
VNIR, $0.5\text{ km}$) and continuous `C13` ($10.3\ \mu\text{m}$ IR,
$2.0\text{ km}$) at native spatial resolution. Full details on DQF partitioning,
$>5\hat{\sigma}_{\text{MAD}}$ local-median spike detection, ROI selection, and
2024 SPE/baseline windows are documented in [`docs/methods.md`](docs/methods.md).
C02 night labels use scan-time solar zenith angle at the stored ROI center;
`rad_std` is retained as a diagnostic and is not the day/night classifier.
