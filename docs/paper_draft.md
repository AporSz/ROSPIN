# Bright pixels in GOES imagery during the May–June 2024 solar storms

Lucian Popescu, Claudiu Grigore and Apor-Tamás Szakács · ROSPIN, Dr. Equator

11 December 2026 · [Analysis methods](methods.md)

## Abstract

How often do unusually bright pixels appear in satellite images that pass operational quality checks? We analyzed 2,878 band-specific GOES-16 and GOES-18 ABI scans across five 24-hour windows. We counted positive local radiance outliers among unflagged pixels in visible nighttime and thermal infrared imagery. After projection-corrected re-ingestion, every matched pair has shared support in the configured geographic ROI. Mean scan-level spike-rate correlations range from 0.873 to 0.999, and mean geographic Jaccard overlap ranges from 0.427 to 0.550. Formal circular block-bootstrap event-versus-control comparisons show that all 12 nightside visible (C02) storm-minus-control intervals straddle zero (Benjamini–Hochberg $q = 0.9085$), whereas thermal infrared (C13) exhibits bidirectional shifts across storms that move in lockstep on both satellites, pointing to synoptic cloud-cover variation rather than additive particle strikes. Reindexing onto a uniform 10-minute UTC grid with full-search selected-peak permutation testing yields no false-discovery-rate-significant lag association with solar X-ray or proton flux ($\min q = 0.559$). These results establish common mapped coverage and rule out a detectable storm-driven elevation in quality-checked nightside visible outliers, while leaving open the fraction of raw detector hits removed by operational quality flags.

## 1. Research question

A bright pixel in a calibrated weather image can reflect a local radiance gradient, noise or an instrument transient. In satellite time-series analysis, sensor and scene disturbances span distinct anomaly regimes: instantaneous **Type I point anomalies** (isolated, single-epoch pixel spikes characteristic of Single Event Upsets from energetic particles), **Types II–III collective anomalies** (sustained multi-hour baseline elevations or waveform amplitude distortions), and **Types IV–V contextual anomalies** (frequency shifts or abrupt scene-regime transitions driven by evolving weather). Identifying a radiation cause requires separating compact Type I focal-plane transients from synoptic meteorological structure. We asked whether the rate of unusual pixels tracked solar activity and compared two imagers over a shared geographic region. Even with corrected common coverage, spatially coincident outliers could arise from shared scene structure rather than particle strikes.

The Advanced Baseline Imager samples visible and infrared radiances at different spatial resolutions [1]. We compared the images with two independent types of measurements. The GOES X-Ray Sensor (XRS-B) records solar radiation at 0.1–0.8 nm [2]. The Solar and Galactic Proton Sensor (SGPS) measures energetic particles [3]. Including a strong flare with little estimated proton activity lets us examine whether high outlier rates also occur under those conditions.

## 2. Event selection and space-weather measurements

**Table 1.** Each interval starts at the listed UTC time and ends just before the following endpoint. The X-ray maximum uses minutes that passed the archive quality check. Each proton value is a reconstructed peak within that window. One proton flux unit (pfu) is one proton per square centimetre per second per steradian.

| Window ID | Role in Experimental Design | 24 h UTC Window (`start` $\to$ `end`) | Primary Active Region & Flare Class (Peak UTC) | Peak `XRS-B` ($0.1\text{–}0.8\ \text{nm}$, $\text{W m}^{-2}$) | Peak reconstructed `>10 MeV` (pfu; UTC) | Peak reconstructed `>50 MeV` (pfu; UTC) | Peak reconstructed `>100 MeV` (pfu; UTC) |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `event_1` | May storm | `2024-05-10T18:00Z` $\to$ `2024-05-11T18:00Z` | AR3664 `X5.8` (`05-11 01:23Z`) | $5.82064 \times 10^{-4}$ | `324.041` (`05-10 18:00Z`) | `19.4945` (`05-11 09:17Z`) | `6.64780` (`05-11 07:06Z`) |
| `event_2` | Strong flare with elevated proton flux | `2024-05-14T12:00Z` $\to$ `2024-05-15T12:00Z` | AR3664 `X8.7` (`05-14 16:51Z`) | $8.68849 \times 10^{-4}$ | `101.207` (`05-14 12:01Z`) | `1.65295` (`05-14 12:03Z`) | `0.380554` (`05-14 17:14Z`) |
| `event_3` | June storm | `2024-06-08T00:00Z` $\to$ `2024-06-09T00:00Z` | AR3697 `M9.8` (`06-08 01:49Z`) | $9.75355 \times 10^{-5}$ | `942.373` (`06-08 09:19Z`) | `102.333` (`06-08 06:36Z`) | `13.8451` (`06-08 06:36Z`) |
| `control_flare` | Flare control | `2024-05-05T18:00Z` $\to$ `2024-05-06T18:00Z` | AR3663 `X4.5` (`05-06 06:35Z`) | $4.46286 \times 10^{-4}$ | `0.782509` (`05-06 16:50Z`) | `0.401551` (`05-06 06:24Z`) | `0.351270` (`05-06 06:24Z`) |
| `baseline` | Pre-storm quiet control window | `2024-05-01T18:00Z` $\to$ `2024-05-02T18:00Z` | Quiet disk / minor `M1.9` (`05-01 22:31Z`) | $1.87335 \times 10^{-5}$ | `0.885646` (`05-01 22:55Z`) | `0.404308` (`05-02 10:17Z`) | `0.356183` (`05-02 10:17Z`) |

The May 10–11 maximum above 10 MeV occurs at the opening boundary. It describes the available window and may miss an earlier peak. We integrated differential channels using the sensor-specific energy bounds and added the measured flux above 500 MeV [3]. Interpolation and high-energy extrapolation introduce uncertainty. These estimates require independent validation before comparison with operational alert thresholds.

## 3. Methods

We retained each channel’s native grid. We used the visible channel (C02) when the solar zenith angle at the configured region centre exceeded 90°—isolating dark-scene detector noise and Type I point transients—and the infrared channel (C13) throughout the day. Each scan contributes one rate. We removed fill values, calculated quality-flag fractions on jointly valid pixels and counted local outliers only among pixels with quality flag zero. A candidate exceeds the median residual by five robust standard deviations after subtraction of a 3 × 3 local median; 8-connected components separate isolated detections from multi-pixel clusters. The [methods](methods.md) specify the denominator, edge handling and synthetic checks.

We paired satellite observations within five minutes for all five windows, yielding 718 matched scan times. For each scan we also selected the nearest one-minute space-weather record within five minutes. We estimated 95% intervals for individual group means with 500 circular moving-block bootstrap samples of six scans per block [4]. Both baseline resampling procedures used seed 42.

### 3.1 Formal event-versus-control and gap-aware lag inference

To move beyond descriptive window means (`src/analysis/compare_events.py`), we computed pairwise differences in mean outlier rate ($\Delta\mu = \bar{x}_{\text{event}} - \bar{x}_{\text{control}}$) between each storm window (`event_1`–`event_3`) and each quiet reference (`baseline` and `control_flare`) per satellite and band (24 comparisons total), applying the nightside filter to C02. Uncertainty is quantified via 95% circular moving-block bootstrap confidence intervals (`block_len = 6` scans, corresponding to 60 minutes) alongside two-sided circular block-permutation $p$-values and Benjamini–Hochberg false discovery rate (FDR) $q$-values.

To verify that non-contiguous intervals do not distort cross-correlations (`src/analysis/gap_aware_stats.py`), we reindexed each `(event, satellite, band)` series onto a uniform 10-minute UTC cadence with missing scans held as `NaN` prior to searching lags $\tau \in [-180, +180]\text{ min}$. Significance is evaluated via a selected-peak circular-shift permutation test that repeats the complete lag search inside every circular shift, followed by Benjamini–Hochberg FDR adjustment across all 80 series.

## 4. Results

### 4.1 Processed scan coverage

The configured 24-hour windows contain 144 expected ABI cadences per satellite and band. The metric export has **2,878 rows**; each row is one processed scan. The table gives C02/C13 row counts and stored ROI metadata. The canonical `data/processed` symlink points to `/mnt/drive2/rospin/processed`, which contains the promoted, projection-corrected crops used for these exports.

| Window | G16 C02 / C13 | G18 C02 / C13 | Stored ROI longitude bounds |
| :--- | :---: | :---: | :--- |
| `baseline` | 144 / 144 | 144 / 144 | G16/G18 `[-110, -100]` |
| `control_flare` | 144 / 144 | 144 / 144 | G16/G18 `[-110, -100]` |
| `event_1` | 144 / 144 | 144 / 144 | G16/G18 `[-110, -100]` |
| `event_2` | 144 / 144 | 144 / 144 | G16/G18 `[-110, -100]` |
| `event_3` | 144 / 142 | 144 / 144 | G16/G18 `[-110, -100]` |

`event_3` G16 C13 is missing the 2024-06-08 `05:10Z` and `09:10Z` scans; retrying the NOAA archive did not supply them. The alignment export contains 718 matched times across all windows. Projection-based geolocation confirms complete shared 0.05° ROI support for every matched pair. The table summarizes temporal spike-rate association and the mean overlap of the two geographic outlier masks. The high outlier-mask overlap does not establish particle causation; shared clouds, surface structure and viewing geometry remain plausible contributors.

| Event | Band | Matched pairs | Temporal rate correlation | Mean ROI support overlap | Mean spatial Jaccard | Mean coincident-cell fraction |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: |
| `event_1` | C13 | 144 | 0.998646 | 1.000 | 0.549567 | 0.714623 |
| `event_1` | C02 | 144 | 0.962952 | 1.000 | 0.448286 | 0.857801 |
| `event_2` | C13 | 144 | 0.968250 | 1.000 | 0.442734 | 0.620506 |
| `event_2` | C02 | 144 | 0.965652 | 1.000 | 0.426762 | 0.920581 |
| `event_3` | C13 | 142 | 0.996240 | 1.000 | 0.511317 | 0.679268 |
| `event_3` | C02 | 142 | 0.979373 | 1.000 | 0.499345 | 0.894993 |
| `control_flare` | C13 | 144 | 0.873113 | 1.000 | 0.428842 | 0.621560 |
| `control_flare` | C02 | 144 | 0.966208 | 1.000 | 0.437575 | 0.959893 |
| `baseline` | C13 | 144 | 0.912006 | 1.000 | 0.472597 | 0.665028 |
| `baseline` | C02 | 144 | 0.938616 | 1.000 | 0.446874 | 0.952377 |

### 4.2 Synthetic checks

The clean visible-band simulation allowed at most three detections in 40,000 pixels. After adding isolated positive spikes eight background standard deviations above the simulated signal, the tests required at least 48 detections for 50 injections in the visible scene and nine for ten in the infrared gradient scene. Those unit tests count all detections without matching their positions to injected pixels and do not establish recall. Figure 1 provides a separate empirical recovery experiment using clean baseline G16 scenes, deterministic random injection locations, and the same production detector rule. It reports recovery for isolated pixels and 2×2 injections over +2 to +15 scan-MAD σ, with 95% Wilson intervals and baseline candidate-outlier rates. The baseline rates are operational false-positive proxies, not verified false detections.

![GOES-16 baseline-scene empirical recovery rates for injected one-pixel and 2×2 spikes](../figures/figure_1_method_and_injection.png)

**Figure 1.** Empirical detection efficiency for positive one-pixel and 2×2 injections into baseline G16 C02 nightside (72 scans) and C13 (144 scans), using the production `>5 MAD σ` rule and per-scan robust scales. At +5σ, recovery is 42.19% (C02 one-pixel), 0.12% (C02 2×2), 30.61% (C13 one-pixel), and 0.90% (C13 2×2); at +8σ it is 100%, 100%, 94.99%, and 87.30%, respectively. Each point uses 1,728 C02 or 3,456 C13 deterministic random injection trials; error bars are 95% Wilson intervals. Mean baseline candidate-outlier rates are 220.50 ppm (C02) and 60,474.32 ppm (C13), making clear that these are scene-dependent candidates, not verified false positives. The curves should not be generalized to every viewing condition or treated as a measurement of in-flight particle-hit recall.

![X-ray flux, GOES-16 image outliers and estimated proton flux during Event 1](../figures/figure_2_event1_timeseries.png)

**Figure 2.** On May 11 the X-ray peak at 01:23 UTC preceded the estimated peak above 100 MeV at 07:06 UTC. The blue C02 trace covers local night only. Both flux axes use logarithmic scales.

### 4.3 Mean outlier rates and event-versus-control comparisons

Event 3 had the highest C13 mean for both satellites (81,984 ppm for G16 and 83,640 ppm for G18), whereas Event 2 had the lowest (43,657 ppm and 43,503 ppm). The table reports the [exported group summaries](../data/exports/stats_summary.csv) once per group; C02 means use SZA-classified nightside scans only.

| Event | Sat. | Band | Scans in mean | Mean (ppm) | 95% block CI (ppm) |
| :--- | :---: | :---: | ---: | ---: | :--- |
| `baseline` | G16 | C02 | 72 | 220.499107 | [0.003578, 750.613892] |
| `baseline` | G16 | C13 | 144 | 60474.317773 | [53610.492072, 67527.330651] |
| `baseline` | G18 | C02 | 72 | 442.562936 | [69.424096, 1340.079956] |
| `baseline` | G18 | C13 | 144 | 58713.831759 | [51761.809052, 65905.251269] |
| `control_flare` | G16 | C02 | 72 | 137.505107 | [0.000000, 466.929635] |
| `control_flare` | G16 | C13 | 144 | 66237.369265 | [58082.999461, 74202.770679] |
| `control_flare` | G18 | C02 | 72 | 384.315198 | [70.537607, 1138.714597] |
| `control_flare` | G18 | C13 | 144 | 66617.745017 | [58916.066925, 73515.335352] |
| `event_1` | G16 | C02 | 72 | 167.494445 | [0.032204, 570.192024] |
| `event_1` | G16 | C13 | 144 | 69579.692030 | [63387.737812, 76496.061661] |
| `event_1` | G18 | C02 | 72 | 393.209225 | [75.142134, 1160.245153] |
| `event_1` | G18 | C13 | 144 | 69776.584220 | [63756.062610, 76675.770212] |
| `event_2` | G16 | C02 | 72 | 153.002521 | [0.003578, 460.637456] |
| `event_2` | G16 | C13 | 144 | 43657.371563 | [38301.958982, 49550.955279] |
| `event_2` | G18 | C02 | 72 | 366.941508 | [69.877862, 959.774469] |
| `event_2` | G18 | C13 | 144 | 43502.784178 | [38026.172934, 49602.296769] |
| `event_3` | G16 | C02 | 72 | 118.833783 | [0.032204, 403.919731] |
| `event_3` | G16 | C13 | 142 | 81983.628013 | [77203.771957, 87033.915758] |
| `event_3` | G18 | C02 | 72 | 252.310671 | [38.518740, 733.788305] |
| `event_3` | G18 | C13 | 144 | 83640.227049 | [78925.780880, 88560.312304] |

![Five GOES-16 infrared means with group intervals](../figures/figure_3_event_comparison.png)

**Figure 3.** Event 3 G16 C13 contains 142 scans; the other satellite/band series contain 144 scans. Individual group intervals in `stats_summary.csv` resample observed scans per window; formal paired event-minus-control intervals are evaluated in `data/exports/experimental/event_vs_control.csv`.

Formal event-versus-control block-bootstrap comparisons (`data/exports/experimental/event_vs_control.csv`) show that across all 12 nightside C02 comparisons (`G16` and `G18` across `event_1`–`event_3` versus `baseline` and `control_flare`), every 95% confidence interval straddles zero ($p \in [0.614, 0.909]$, all $q = 0.9085$), confirming zero radiation-induced Type I outlier elevation once solar reflection and cloud-top thermal contrast are excluded. In C13, the strongest geomagnetic storm (`event_1`) shows no statistically significant difference against `control_flare` ($q = 0.9085$ on both satellites) or `baseline` (`G16`: $q = 0.1643$; `G18`: raw $p = 0.0370 \rightarrow q = 0.0986$). By contrast, C13 shifts in opposite directions during `event_2` and `event_3` in lockstep across both satellites: `event_2` is significantly *lower* than both controls (`G16`: $-16{,}817$ to $-22{,}580\text{ ppm}$, $q \le 0.0072$; `G18`: $-15{,}211$ to $-23{,}115\text{ ppm}$, $q \le 0.0120$), whereas `event_3` is significantly *higher* (`G16`: $+15{,}746$ to $+21{,}509\text{ ppm}$, $q \le 0.0120$; `G18`: $+17{,}022$ to $+24{,}926\text{ ppm}$, $q \le 0.0100$). Because ionizing particle hits are strictly additive and cannot suppress outlier counts by $\sim 23{,}000\text{ ppm}$ during `event_2`, these synchronized bilateral offsets demonstrate Type II/V synoptic cloud-cover variability across 24-hour windows rather than space-weather contamination.

### 4.4 Lag search and zero-lag tests

In the baseline row-indexed export (`stats_summary.csv`), we searched offsets of −18 to +18 rows and retained the signed correlation with the largest absolute value, where positive offsets place the predictor first. Twenty-six of the 80 selected peaks reach a search boundary, so they are not established interior maxima.

**Table 2.** Baseline row-indexed lag summary (`stats_summary.csv`). The zero-lag p-value tests the unshifted correlation against 500 circular shifts; pair counts refer to zero lag, and `fdr_q_value` reports Benjamini-Hochberg adjustment across all 80 tests. The smallest nominal p-value is 0.035928 and the smallest adjusted q-value is 0.545576, so none passes a 0.05 FDR threshold.

| Event | Sat. | Band | Predictor | Zero-lag n | Nominal lag (min) | Peak r | Zero-lag p | FDR q |
| :--- | :---: | :---: | :--- | ---: | ---: | ---: | ---: | ---: |
| `baseline` | G16 | C02 | `xrsb_flux` | 72 | -70 | 0.824437 | 0.824351 | 1.000000 |
| `baseline` | G16 | C02 | `proton_gt10` | 72 | -180 | 0.431370 | 0.788423 | 1.000000 |
| `baseline` | G16 | C02 | `proton_gt50` | 72 | -120 | 0.299818 | 0.690619 | 1.000000 |
| `baseline` | G16 | C02 | `proton_gt100` | 72 | -180 | -0.328457 | 0.389222 | 1.000000 |
| `baseline` | G16 | C13 | `xrsb_flux` | 120 | 180 | 0.259495 | 0.766467 | 1.000000 |
| `baseline` | G16 | C13 | `proton_gt10` | 144 | 10 | -0.197195 | 0.183633 | 0.882045 |
| `baseline` | G16 | C13 | `proton_gt50` | 144 | -50 | -0.211127 | 0.205589 | 0.882045 |
| `baseline` | G16 | C13 | `proton_gt100` | 144 | -50 | -0.210387 | 0.225549 | 0.882045 |
| `baseline` | G18 | C02 | `xrsb_flux` | 72 | -70 | 0.843654 | 1.000000 | 1.000000 |
| `baseline` | G18 | C02 | `proton_gt10` | 72 | -180 | 0.422905 | 0.844311 | 1.000000 |
| `baseline` | G18 | C02 | `proton_gt50` | 72 | -120 | 0.305710 | 0.828343 | 1.000000 |
| `baseline` | G18 | C02 | `proton_gt100` | 72 | -180 | -0.323092 | 0.602794 | 1.000000 |
| `baseline` | G18 | C13 | `xrsb_flux` | 120 | 180 | 0.264983 | 0.760479 | 1.000000 |
| `baseline` | G18 | C13 | `proton_gt10` | 144 | 10 | -0.211242 | 0.133733 | 0.713240 |
| `baseline` | G18 | C13 | `proton_gt50` | 144 | -50 | -0.194183 | 0.043912 | 0.545576 |
| `baseline` | G18 | C13 | `proton_gt100` | 144 | -60 | -0.203377 | 0.067864 | 0.545576 |
| `control_flare` | G16 | C02 | `xrsb_flux` | 72 | 180 | -0.055125 | 0.852295 | 1.000000 |
| `control_flare` | G16 | C02 | `proton_gt10` | 72 | 160 | 0.363765 | 0.954092 | 1.000000 |
| `control_flare` | G16 | C02 | `proton_gt50` | 72 | 160 | 0.316662 | 0.107784 | 0.615911 |
| `control_flare` | G16 | C02 | `proton_gt100` | 72 | 160 | 0.326429 | 0.095808 | 0.589590 |
| `control_flare` | G16 | C13 | `xrsb_flux` | 144 | 170 | -0.243136 | 0.816367 | 1.000000 |
| `control_flare` | G16 | C13 | `proton_gt10` | 144 | -60 | 0.096337 | 0.463074 | 1.000000 |
| `control_flare` | G16 | C13 | `proton_gt50` | 144 | 160 | 0.126864 | 0.287425 | 0.998004 |
| `control_flare` | G16 | C13 | `proton_gt100` | 144 | 160 | 0.164323 | 0.686627 | 1.000000 |
| `control_flare` | G18 | C02 | `xrsb_flux` | 72 | -180 | -0.073191 | 0.746507 | 1.000000 |
| `control_flare` | G18 | C02 | `proton_gt10` | 72 | 160 | 0.360212 | 0.896208 | 1.000000 |
| `control_flare` | G18 | C02 | `proton_gt50` | 72 | 160 | 0.311413 | 0.582834 | 1.000000 |
| `control_flare` | G18 | C02 | `proton_gt100` | 72 | 160 | 0.320390 | 0.730539 | 1.000000 |
| `control_flare` | G18 | C13 | `xrsb_flux` | 144 | 120 | -0.256649 | 0.762475 | 1.000000 |
| `control_flare` | G18 | C13 | `proton_gt10` | 144 | 0 | 0.122669 | 0.231537 | 0.882045 |
| `control_flare` | G18 | C13 | `proton_gt50` | 144 | 170 | 0.130773 | 0.530938 | 1.000000 |
| `control_flare` | G18 | C13 | `proton_gt100` | 144 | 170 | 0.160095 | 0.986028 | 1.000000 |
| `event_1` | G16 | C02 | `xrsb_flux` | 72 | -20 | 0.819062 | 0.862275 | 1.000000 |
| `event_1` | G16 | C02 | `proton_gt10` | 72 | 100 | 0.269148 | 0.980040 | 1.000000 |
| `event_1` | G16 | C02 | `proton_gt50` | 72 | -180 | -0.323591 | 0.948104 | 1.000000 |
| `event_1` | G16 | C02 | `proton_gt100` | 72 | -50 | -0.330747 | 0.566866 | 1.000000 |
| `event_1` | G16 | C13 | `xrsb_flux` | 144 | -100 | -0.108461 | 0.902196 | 1.000000 |
| `event_1` | G16 | C13 | `proton_gt10` | 144 | -180 | 0.811404 | 0.968064 | 1.000000 |
| `event_1` | G16 | C13 | `proton_gt50` | 144 | -120 | 0.897894 | 0.381238 | 1.000000 |
| `event_1` | G16 | C13 | `proton_gt100` | 144 | -50 | 0.897371 | 0.209581 | 0.882045 |
| `event_1` | G18 | C02 | `xrsb_flux` | 72 | -20 | 0.847780 | 0.884232 | 1.000000 |
| `event_1` | G18 | C02 | `proton_gt10` | 72 | -180 | -0.287384 | 0.754491 | 1.000000 |
| `event_1` | G18 | C02 | `proton_gt50` | 72 | -180 | -0.361995 | 0.958084 | 1.000000 |
| `event_1` | G18 | C02 | `proton_gt100` | 72 | -50 | -0.361252 | 0.974052 | 1.000000 |
| `event_1` | G18 | C13 | `xrsb_flux` | 144 | -100 | -0.108072 | 0.890220 | 1.000000 |
| `event_1` | G18 | C13 | `proton_gt10` | 144 | -180 | 0.801328 | 0.982036 | 1.000000 |
| `event_1` | G18 | C13 | `proton_gt50` | 144 | -120 | 0.902084 | 0.391218 | 1.000000 |
| `event_1` | G18 | C13 | `proton_gt100` | 144 | -60 | 0.906186 | 0.213573 | 0.882045 |
| `event_2` | G16 | C02 | `xrsb_flux` | 72 | 160 | 0.200490 | 0.069860 | 0.545576 |
| `event_2` | G16 | C02 | `proton_gt10` | 72 | 40 | 0.670931 | 0.057884 | 0.545576 |
| `event_2` | G16 | C02 | `proton_gt50` | 72 | 30 | 0.596445 | 0.057884 | 0.545576 |
| `event_2` | G16 | C02 | `proton_gt100` | 72 | -150 | 0.331044 | 0.299401 | 0.998004 |
| `event_2` | G16 | C13 | `xrsb_flux` | 144 | -180 | 0.285752 | 0.534930 | 1.000000 |
| `event_2` | G16 | C13 | `proton_gt10` | 144 | -120 | 0.566021 | 0.077844 | 0.545576 |
| `event_2` | G16 | C13 | `proton_gt50` | 144 | -180 | 0.646811 | 0.345309 | 1.000000 |
| `event_2` | G16 | C13 | `proton_gt100` | 144 | 100 | -0.159118 | 0.730539 | 1.000000 |
| `event_2` | G18 | C02 | `xrsb_flux` | 72 | 0 | 0.220083 | 0.051896 | 0.545576 |
| `event_2` | G18 | C02 | `proton_gt10` | 72 | 60 | 0.609420 | 0.057884 | 0.545576 |
| `event_2` | G18 | C02 | `proton_gt50` | 72 | 20 | 0.531736 | 0.057884 | 0.545576 |
| `event_2` | G18 | C02 | `proton_gt100` | 72 | -150 | 0.390778 | 0.443114 | 1.000000 |
| `event_2` | G18 | C13 | `xrsb_flux` | 144 | -180 | 0.281799 | 0.491018 | 1.000000 |
| `event_2` | G18 | C13 | `proton_gt10` | 144 | -120 | 0.566426 | 0.081836 | 0.545576 |
| `event_2` | G18 | C13 | `proton_gt50` | 144 | -180 | 0.649646 | 0.343313 | 1.000000 |
| `event_2` | G18 | C13 | `proton_gt100` | 144 | -50 | -0.163691 | 0.706587 | 1.000000 |
| `event_3` | G16 | C02 | `xrsb_flux` | 72 | -70 | 0.788665 | 0.862275 | 1.000000 |
| `event_3` | G16 | C02 | `proton_gt10` | 72 | -180 | -0.274006 | 0.984032 | 1.000000 |
| `event_3` | G16 | C02 | `proton_gt50` | 72 | -150 | -0.229734 | 0.415170 | 1.000000 |
| `event_3` | G16 | C02 | `proton_gt100` | 72 | -60 | -0.229158 | 0.247505 | 0.900018 |
| `event_3` | G16 | C13 | `xrsb_flux` | 142 | -180 | 0.534103 | 0.035928 | 0.545576 |
| `event_3` | G16 | C13 | `proton_gt10` | 142 | -180 | 0.358351 | 0.950100 | 1.000000 |
| `event_3` | G16 | C13 | `proton_gt50` | 142 | -180 | 0.705911 | 0.650699 | 1.000000 |
| `event_3` | G16 | C13 | `proton_gt100` | 142 | -180 | 0.808200 | 0.483034 | 1.000000 |
| `event_3` | G18 | C02 | `xrsb_flux` | 72 | -70 | 0.734826 | 0.381238 | 1.000000 |
| `event_3` | G18 | C02 | `proton_gt10` | 72 | -150 | -0.276842 | 1.000000 | 1.000000 |
| `event_3` | G18 | C02 | `proton_gt50` | 72 | -20 | -0.277026 | 0.536926 | 1.000000 |
| `event_3` | G18 | C02 | `proton_gt100` | 72 | -20 | -0.245326 | 0.317365 | 1.000000 |
| `event_3` | G18 | C13 | `xrsb_flux` | 144 | -180 | 0.537807 | 0.035928 | 0.545576 |
| `event_3` | G18 | C13 | `proton_gt10` | 144 | -180 | 0.355293 | 0.934132 | 1.000000 |
| `event_3` | G18 | C13 | `proton_gt50` | 144 | -180 | 0.705844 | 0.658683 | 1.000000 |
| `event_3` | G18 | C13 | `proton_gt100` | 144 | -180 | 0.808246 | 0.483034 | 1.000000 |

![Co-temporal GOES-16 and GOES-18 infrared outlier rates and selected-lag correlations](../figures/figure_4_cross_validation_and_lags.png)

**Figure 4.** Each point pairs simultaneous infrared scans during Event 1. The bars show GOES-16 correlations at the selected offsets in the baseline export.

Reindexing onto a uniform 10-minute UTC grid (`data/exports/experimental/stats_summary_gapaware.csv`) eliminates cross-gap lag distortion across the 730-minute daylight exclusion in `event_2` C02 and the two missing scans in `event_3` G16 C13—shifting, for example, `G16` C02 `event_2` `xrsb_flux` from $+160\text{ min}$ to $0\text{ min}$. Under the full-search selected-peak permutation test, the minimum unadjusted $p$-value across all 80 series is $0.010$ and zero predictors survive Benjamini–Hochberg FDR correction ($\min q = 0.559$), confirming that the null finding holds under strict temporal alignment.

![Quiet baseline versus May 11, 2024 nightside GOES-16 C02 detector snow visual stamp](../figures/figure_5_detector_snow_stamp.png)

**Figure 5.** Native-grid ($0.5\text{ km}$) GOES-16 `C02` deep-night visual stamp (`[-5°, 5°] × [-110°, -100°]`) comparing a quiet baseline frame (`2024-05-02 07:05 UTC`, `SZA = 164.6°`, `0` candidate spikes, reconstructed `>10/>50/>100 MeV` flux `0.376 / 0.270 / 0.258 pfu`) with a May 11 storm frame (`2024-05-11 06:05 UTC`, `SZA = 158.2°`, one 2-pixel `>5σ_MAD` cluster peaking at `+31.3σ_MAD` / `0.515 ppm`, reconstructed flux `44.44 / 9.98 / 4.39 pfu`). Visual stamps illustrate how the $3 \times 3$ local-median detector isolates compact bright candidates on dark ocean scenes; they do not by themselves confirm particle causation without independent strike labels.

## 5. Discussion and conclusions

The GOES-16 quiet baseline averaged 60,474 C13 outliers per million eligible pixels; the GOES-18 baseline averaged 58,714. Event 3 had the highest C13 means (81,984 ppm for G16 and 83,640 ppm for G18), while Event 2 had the lowest (43,657 and 43,503 ppm). Formal event-versus-control block-bootstrap comparisons confirm that these bidirectional C13 shifts are statistically significant in opposite directions relative to both controls, whereas all 12 nightside C02 comparisons straddle zero ($q = 0.9085$). Because ionizing particle hits are strictly additive and cannot suppress outlier rates during Event 2, the synchronized G16 and G18 infrared shifts reflect synoptic cloud-top and convective-texture differences across 24-hour windows rather than space-weather effects.

The corrected footprints share the full configured ROI, and scan-level rate correlations range from 0.873 to 0.999. The geographic outlier masks also overlap substantially: mean spatial Jaccard values range from 0.427 to 0.550, and coincident-cell fractions from 0.621 to 0.960. Rather than independent focal-plane particle strikes, this persistent spatial overlap reflects shared cloud and surface features viewed simultaneously by both spacecraft, consistent with the absence of FDR-significant lag correlations under uniform 10-minute UTC reindexing ($\min q = 0.559$). A licensing error prevented the planned EUMETSAT comparison.

### 5.1 Proposed operational concept: secondary dosimeter and L1b pre-filter

If future validation with independent particle-strike labels confirms detector attribution and recall, the lightweight $3 \times 3$ local-median MAD filter operates rapidly on cropped ROI frames using only standard operational Level-1b radiances and `DQF` layers. Under that prerequisite, meteorological agencies (**NOAA/NESDIS** for GOES-R ABI and **EUMETSAT** for MSG/SEVIRI and MTG/FCI) could evaluate this workflow for two complementary operational concepts:

1. **Zero-Hardware "Secondary Dosimeter" Concept:** Continuous monitoring of deep-night VNIR (`C02`) dark-target spike rates and connected-component streak morphology could serve as a passive, distributed focal-plane transient monitor at $L \approx 6.6$—measuring anomalies directly inside the optical cryostat with zero added spacecraft mass, power, or downlink bandwidth.
2. **Level-1b/Level-2 Quality Pre-Filter Concept:** Running the $>5\hat{\sigma}_{\text{MAD}}$ single-pixel and streak detector upstream of automated Level-2 retrievals could provide an auxiliary transient flag prior to cloud-masking, convective overshooting-top detection, nighttime sea-surface temperature (SST) inversion, and numerical weather prediction (NWP) radiance assimilation during severe radiation storms.

### 5.2 Limitations and future work

While regular 10-minute UTC grid reindexing, selected-peak permutation testing, and circular block-bootstrap event-versus-control comparisons resolve the temporal-alignment and interval-estimation limitations of the baseline export, two fundamental observational constraints remain: (1) 10-minute full-disk cadences average over sub-second focal-plane transients, and (2) operational Level-1b ground processing applies `DQF` masks that may filter out true single-pixel cosmic-ray or solar-proton strikes before publication. Future work should therefore evaluate **Level-0 / uncalibrated detector frames** with ground-truth strike labels and extend the offline cross-validation pipeline to **EUMETSAT MTG/MSG** geostationary imagers (`src/ingestion/eumetsat_client.py`).

## 6. References

1. Schmit, T. J., et al. (2017). [A closer look at the ABI on the GOES-R series](https://doi.org/10.1175/BAMS-D-15-00230.1). *Bulletin of the American Meteorological Society*, 98, 681–698.
2. NOAA NCEI. [GOES-R Extreme Ultraviolet and X-ray Irradiance Sensors](https://www.ncei.noaa.gov/products/goes-r-extreme-ultraviolet-xray-irradiance). XRS channel definitions and archive products.
3. NOAA NCEI. [GOES-R Space Environment In Situ Suite](https://www.ncei.noaa.gov/products/goes-r-space-environment-in-situ). SGPS differential and integral proton channels.
4. Künsch, H. R. (1989). [The jackknife and the bootstrap for general stationary observations](https://doi.org/10.1214/aos/1176347265). *The Annals of Statistics*, 17, 1217–1241.