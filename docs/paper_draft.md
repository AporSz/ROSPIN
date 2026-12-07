# Quantifying Energetic-Proton "Snow" Anomalies and Operational Flagging Limits in Geostationary Meteorological Imagers During the 2024 Solar Cycle 25 Storms

> **Manuscript Working Draft (`Paper Draft v1.0`, generated outputs 2026-12-06)**
> **Authors:** Lucian Popescu, Claudiu Grigore, Apor-Tamás Szakács *(ROSPIN — Dr. Equator)*  
> **Companion Methodology Specification:** [`docs/methods.md`](methods.md)

---

## Abstract

- **Context:** Intense Solar Proton Events (SPEs) inject relativistic and high-energy protons ($>10\text{–}100\text{ MeV}$) into geostationary orbit ($L \approx 6.6$), depositing transient ionization charge ("detector snow" / single-event upsets, SEUs) in spaceborne optical and infrared focal-plane arrays.
- **Gap:** While raw coronagraph imagery (e.g., SOHO/LASCO) displays dramatic proton snowstorms, the extent to which unflagged single-pixel transients survive on-board/ground Level-1b radiometric calibration and Data Quality Flagging (`DQF`) in operational Earth-observing imagers (GOES-16/18 ABI) remains poorly quantified.
- **Methods:** We processed 1,726 available native-grid scans across five configured 24-hour windows, with C02 restricted to 72 SZA-classified nightside scans per complete window and C13 processed at all available cadences. GOES-18 coverage is available for event_1 only. The stored event_1 ROI is `[-5°, 5°] × [-95°, -85°]`; other processed windows use `[-5°, 5°] × [-110°, -100°]`. Synthetic injection tests and a 48-row lag/block-bootstrap/circular-shift analysis were run with fixed seeds.
- **Results:** The smallest nominal circular-shift p-value was 0.041916 for event_1 G18 C02 versus reconstructed `proton_gt10` at a +110-minute peak lag (72 finite pairs; peak $r=0.792646$). This is one of 48 unadjusted comparisons and uses the historical event_1 ROI; it is exploratory, not evidence of proton causation. Event_3 C13 has 142/144 scans, with two NOAA-unavailable cadences. The generated bootstrap intervals describe each group mean outlier rate, not event-minus-control effects.
- **Conclusion:** These outputs demonstrate a reproducible analysis workflow, not a validated operational resilience threshold or proof of energetic-proton-induced ABI anomalies. ROI inconsistency, incomplete event_3 cadence, limited GOES-18 event coverage, and reconstructed proton-flux assumptions constrain interpretation.

---

## 1. Introduction & Physical Background

### 1.1 Physical Mechanism: Prompt Solar Photons vs. Penetrating Energetic Protons
- **Electromagnetic flare emission (`XRS`):** Soft X-rays ($0.1\text{–}0.8\ \text{nm}$) and EUV photons travel radially at $c$, arriving at $1\text{ AU}$ in $\sim 8.3\text{ minutes}$. They ionize Earth's sunlit D-region ionosphere but **do not penetrate spacecraft detector shielding** to generate isolated pixel charge spikes, particularly on the nightside hemisphere.
- **Solar Energetic Particles (`SGPS`):** Relativistic and high-energy protons ($>10\text{ MeV}$, $>50\text{ MeV}$, and $>100\text{ MeV}$) accelerated at coronal flare reconnection sites and interplanetary CME-driven shocks propagate along Parker spiral magnetic field lines, arriving tens of minutes to hours later and persisting for days (Hayakawa et al., 2025).
- **Focal-plane interaction:** Protons above $\sim 30\text{–}100\text{ MeV}$ penetrate optical baffles and cryostat walls, depositing localized electron–hole pairs in silicon VNIR (`C02`) and HgCdTe IR (`C13`) detector elements, manifesting as isolated positive single-frame radiance transients ("snow").

### 1.2 Operational Calibration & Masking on GOES-R ABI Level-1b
- The GOES-R Advanced Baseline Imager (ABI) acquires full-disk frames (`ABI-L1b-RadF`) every 10 minutes (Mode 6) across 16 spectral bands at $0.5\text{–}2.0\text{ km}$ nadir resolution (Schmit et al., 2017).
- Ground processing applies radiometric calibration, focal-plane temperature checks, cosmic-ray/impulse mitigation, off-disk space masking, and per-pixel Data Quality Flags (`DQF` codes `0`–`4`; Kalluri et al., 2018).
- **Key scientific unknown:** Does operational L1b processing intercept 100% of SPE proton hits (raising `DQF != 0` rates during storms), do unflagged spikes leak into `DQF == 0` science radiances, or is any residual leakage below natural radiometric noise?

### 1.3 Research Questions & Falsifiable Hypotheses
- **$H_1$ (Proton vs. Photon Causality):** If ABI anomalies are driven by penetrating particles rather than flare photons, anomaly metrics (`outlier_rate_ppm` and/or `dqf_nonzero_frac`) will track delayed `SGPS` $>10\text{–}100\text{ MeV}$ proton flux during SPEs (`event_1`, `event_3`), while showing **no excess above `baseline`** during the non-SPE `X4.5` flare (`control_flare`).
- **$H_2$ (Dual-Platform Co-Observing Consistency):** Because GOES-16 ($75.2^\circ\text{W}$) and GOES-18 ($137.2^\circ\text{W}$) both occupy geostationary magnetospheric shells exposed to the same interplanetary SEP enhancement while viewing the same Pacific patch through independent optics, genuine radiation effects should appear elevated on **both** spacecraft simultaneously rather than correlating with local viewing-angle cloud edges.
- **$H_3$ (Detectability & Operational Bound):** Even if ABI on-board/ground despiking suppresses `DQF == 0` snow to near-baseline levels, synthetic spike injection establishes a rigorous quantitative upper bound on unflagged SEU leakage in L1b user products.

---

## 2. Event Selection & Empirical Space-Weather Summary

To decouple energetic proton bombardment from prompt X-ray flare irradiance, we analyze five **24-hour UTC windows** (144 expected full-disk 10-minute ABI cadences each) anchored on the May–June 2024 peak of Solar Cycle 25 (active region NOAA AR3664 and its solar-rotation return AR3697, alongside AR3663). XRS-B maxima below are measured from NOAA's one-minute archive after flag gating. The proton maxima are reconstructed estimates from the fetched SGPS differential channels and measured `>500 MeV` channel using `src/ingestion/fetch_swpc_flux.py`; they are not direct NOAA integral-channel measurements:

| Window ID | Role in Experimental Design | 24 h UTC Window (`start` $\to$ `end`) | Primary Active Region & Flare Class (Peak UTC) | Peak `XRS-B` ($0.1\text{–}0.8\ \text{nm}$, $\text{W m}^{-2}$) | Peak reconstructed `>10 MeV` (pfu; UTC) | Peak reconstructed `>50 MeV` (pfu; UTC) | Peak reconstructed `>100 MeV` (pfu; UTC) |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| **`event_1`** | **SPE #1 (GLE #74 event window)** | `2024-05-10T18:00Z` $\to$ `2024-05-11T18:00Z` | AR3664 **`X5.8`** (`05-11 01:23Z`) | $5.82064 \times 10^{-4}$ | `324.041` (`05-10 18:00Z`) | `19.4945` (`05-11 09:17Z`) | `6.64780` (`05-11 07:06Z`) |
| **`event_2`** | **X8.7 flare + SEP window** | `2024-05-14T12:00Z` $\to$ `2024-05-15T12:00Z` | AR3664 **`X8.7`** (`05-14 16:51Z`) | $8.68849 \times 10^{-4}$ | `101.207` (`05-14 12:01Z`) | `1.65295` (`05-14 12:03Z`) | `0.380554` (`05-14 17:14Z`) |
| **`event_3`** | **June 2024 SPE window** | `2024-06-08T00:00Z` $\to$ `2024-06-09T00:00Z` | AR3697 **`M9.8`** (`06-08 01:49Z`) | $9.75355 \times 10^{-5}$ | `942.373` (`06-08 09:19Z`) | `102.333` (`06-08 06:36Z`) | `13.8451` (`06-08 06:36Z`) |
| **`control_flare`** | **Non-SPE strong-flare control window** | `2024-05-05T18:00Z` $\to$ `2024-05-06T18:00Z` | AR3663 **`X4.5`** (`05-06 06:35Z`) | $4.46286 \times 10^{-4}$ | `0.782509` (`05-06 16:50Z`) | `0.401551` (`05-06 06:24Z`) | `0.351270` (`05-06 06:24Z`) |
| **`baseline`** | **Pre-storm quiet control window** | `2024-05-01T18:00Z` $\to$ `2024-05-02T18:00Z` | Quiet disk / minor **`M1.9`** (`05-01 22:31Z`) | $1.87335 \times 10^{-5}$ | `0.885646` (`05-01 22:55Z`) | `0.404308` (`05-02 10:17Z`) | `0.356183` (`05-02 10:17Z`) |

*Flux provenance and interpretation:* These are maxima computed from the generated one-minute `data/swpc/goes16_swpc_flux.parquet` over each configured 24-hour interval. The XRS-B values are the archived channel; `proton_gt10`, `proton_gt50`, and `proton_gt100` are **reconstructed estimates**, not directly measured integral channels. Differential channels use per-sensor energy bounds and geometric-mean sample energies, interpolate/integrate to 500 MeV, and add the measured `>500 MeV` channel. The resulting peaks differ from earlier draft values and must not be presented as NOAA alert-channel measurements.

---

## 3. Data & Methodology *(Summary — Full Specification in [`docs/methods.md`](methods.md))*

1. **Off-Disk Space Masking and Illumination:** The processed ABI files contain 2-D `Rad(y,x)`/`DQF(y,x)` arrays and scalar UTC `t`. A pixel contributes to the on-disk denominator only when `Rad` and `DQF` are finite and `DQF >= 0`. C02 is classified as nightside using scan-time solar zenith angle at the stored ROI center (`SZA > 90°`); `rad_std` is diagnostic, not the day/night gate.
2. **ROI Provenance:** The current config ROI is `[-5°, 5°] × [-110°, -100°]`. All event_1 G16/G18 products were historically cropped to `[-5°, 5°] × [-95°, -85°]`; their audit rows explicitly report `roi_match_config=false`. Do not describe the event_1 pair as observing the current configured ROI or combine it as if geometry were identical.
3. **Native-Grid Metrics (`src/analysis/metrics.py`):** The pipeline preserves each scan's native grid, tracks DQF code fractions, replaces non-DQF-0 pixels with the DQF-0 scene median before filtering, and reports positive residuals above $5\hat{\sigma}_{\text{MAD}}$ as `outlier_rate_ppm`. Synthetic unit tests support the stated injection threshold; the generated figure's nominal threshold curve is a separate synthetic visualization, not an observed storm response.
4. **Cross-Platform Pairing & EUMETSAT Check:** The event_1 alignment manifest contains 144/144 G16/G18 pairs with a maximum absolute offset of 1.7 s, but both products use the historical ROI above. GOES-18 scan metrics are available only for event_1; no all-event G18 comparison was ingested. EUMETSAT HRSEVIRI remains a diagnostic only.
5. **Autocorrelation-Safe Inference (`src/analysis/stats.py`):** The summary joins each scan to the nearest SWPC minute within five minutes, tests integer lags from -18 to +18 ten-minute scans, uses 500 circular moving-block bootstrap resamples (block size six; seed 42) for each metric-group mean, and uses 500 circular shifts (seed 42) for each two-sided permutation p-value. Positive lag means the predictor leads the metric. The reported bootstrap intervals are for a group's mean `outlier_rate_ppm`, not event-minus-baseline contrasts. The 48 permutation tests are unadjusted for multiplicity.

---

## 4. Generated Results (2026-12-06)

### 4.1 Processed scan coverage

The configured 24-hour windows contain 144 expected ABI cadences per satellite and band. The metric export has **1,726 rows**; each row is one processed scan. The table gives C02/C13 row counts. A dash means that satellite/window was not ingested, not that it had zero anomalies.

| Window | G16 C02 / C13 | G18 C02 / C13 | Stored ROI longitude bounds |
| :--- | :---: | :---: | :--- |
| `baseline` | 144 / 144 | — | G16 `[-110, -100]` |
| `control_flare` | 144 / 144 | — | G16 `[-110, -100]` |
| `event_1` | 144 / 144 | 144 / 144 | G16/G18 `[-95, -85]` (historical; differs from config) |
| `event_2` | 144 / 144 | — | G16 `[-110, -100]` |
| `event_3` | 144 / 142 | — | G16 `[-110, -100]` |

`event_3` G16 C13 is missing the 2024-06-08 `05:10Z` and `09:10Z` scans; retrying the NOAA archive did not supply them. The 144 event_1 G16/G18 aligned pairs are therefore a single-window cross-validation set, and both use the historical ROI.

### 4.2 Detector validation and scope of the generated figures

The unit tests retain the acceptance result of at least 48/50 recovered isolated `+8σ` injections on each tested synthetic scene and no more than three false positives on the 40,000-pixel clean C02 case. Figure 1 is a generated method/injection illustration: its plotted amplitude curve is a nominal standardized-threshold exceedance fraction, not a measured storm recovery curve or a minimum-detectable-physical-SEU calibration.

The four generated assets are:

1. [`figure_1_method_and_injection.png`](../figures/figure_1_method_and_injection.png) — stored ROI rectangle, a synthetic single-pixel injection, and nominal threshold behavior.
2. [`figure_2_event1_timeseries.png`](../figures/figure_2_event1_timeseries.png) — XRS-B and reconstructed proton archive series with event_1 G16 C13 and SZA-classified C02 outlier rates. The SWPC series spans the fetched archive; the ABI metrics are event_1 only.
3. [`figure_3_event_comparison.png`](../figures/figure_3_event_comparison.png) — G16 C13 group mean outlier rates with moving-block intervals for the five configured windows.
4. [`figure_4_cross_validation_and_lags.png`](../figures/figure_4_cross_validation_and_lags.png) — event_1 C13 G16/G18 co-temporal scatter and G16 C13 signed correlations at each predictor's maximum-absolute-correlation lag. It does not display a permutation null envelope.

### 4.3 Moving-block intervals for group mean outlier rate

The following are the exact `metric_mean_ppm`, `metric_mean_ci_low_ppm`, and `metric_mean_ci_high_ppm` values in `data/exports/stats_summary.csv`, deduplicated across each group's four predictors. C02 uses the 72 SZA-classified nightside scans; C13 uses all available scans. These are intervals for each group mean, **not** confidence intervals for event-minus-baseline or event-minus-control differences.

| Event | Sat. | Band | Scans in mean | Mean (ppm) | 95% block CI (ppm) |
| :--- | :---: | :---: | ---: | ---: | :--- |
| `baseline` | G16 | C02 | 72 | 1817.546275 | [0.000000, 5108.132762] |
| `baseline` | G16 | C13 | 144 | 78333.311858 | [71834.371134, 84308.486756] |
| `control_flare` | G16 | C02 | 72 | 2315.355912 | [0.000000, 6470.785251] |
| `control_flare` | G16 | C13 | 144 | 88580.521322 | [83133.501792, 94376.609863] |
| `event_1` | G16 | C02 | 72 | 352.728156 | [0.020375, 1056.235308] |
| `event_1` | G16 | C13 | 144 | 86430.212329 | [82029.359434, 91707.996787] |
| `event_1` | G18 | C02 | 72 | 12753.079703 | [70.552287, 28264.735899] |
| `event_1` | G18 | C13 | 144 | 79615.642447 | [73940.761735, 84667.514493] |
| `event_2` | G16 | C02 | 72 | 2264.304114 | [0.004964, 6743.495937] |
| `event_2` | G16 | C13 | 144 | 55876.772599 | [51616.730481, 60515.186284] |
| `event_3` | G16 | C02 | 72 | 1813.711433 | [0.037231, 4941.678533] |
| `event_3` | G16 | C13 | 142 | 80879.869120 | [77926.813867, 83829.080468] |

The elevated event_1 G18 C02 mean cannot be interpreted as a platform effect independently of its historical ROI. The high outlier rates and broad C02 intervals also warrant detector-metric validation before they are interpreted as physical proton-hit rates.

### 4.4 Lag cross-correlation peaks and circular-shift tests

This table reproduces all 48 predictor/group rows in `stats_summary.csv`. `n` is the number of finite joined pairs; lag is in minutes (positive means the predictor leads); `r` is the signed correlation at the lag maximizing absolute correlation; `p` is the two-sided circular-shift p-value. Lags were searched over ±180 minutes. Values are rounded to six decimal places from the generated CSV.

| Event | Sat. | Band | Predictor | n | Peak lag (min) | r | p |
| :--- | :---: | :---: | :--- | ---: | ---: | ---: | ---: |
| `baseline` | G16 | C02 | `xrsb_flux` | 72 | -70 | 0.791273 | 0.099800 |
| `baseline` | G16 | C02 | `proton_gt10` | 72 | 90 | 0.264363 | 0.321357 |
| `baseline` | G16 | C02 | `proton_gt50` | 72 | -90 | -0.230905 | 0.704591 |
| `baseline` | G16 | C02 | `proton_gt100` | 72 | -180 | -0.266268 | 0.361277 |
| `baseline` | G16 | C13 | `xrsb_flux` | 120 | -150 | -0.199133 | 0.782435 |
| `baseline` | G16 | C13 | `proton_gt10` | 144 | 170 | 0.138686 | 0.473054 |
| `baseline` | G16 | C13 | `proton_gt50` | 144 | 180 | 0.175596 | 0.169661 |
| `baseline` | G16 | C13 | `proton_gt100` | 144 | -150 | -0.162138 | 0.125749 |
| `control_flare` | G16 | C02 | `xrsb_flux` | 72 | -140 | -0.096259 | 0.858283 |
| `control_flare` | G16 | C02 | `proton_gt10` | 72 | 160 | 0.357283 | 0.518962 |
| `control_flare` | G16 | C02 | `proton_gt50` | 72 | 160 | 0.313905 | 0.203593 |
| `control_flare` | G16 | C02 | `proton_gt100` | 72 | 160 | 0.324077 | 0.133733 |
| `control_flare` | G16 | C13 | `xrsb_flux` | 144 | -180 | 0.309586 | 0.455090 |
| `control_flare` | G16 | C13 | `proton_gt10` | 144 | -180 | -0.229275 | 0.506986 |
| `control_flare` | G16 | C13 | `proton_gt50` | 144 | -150 | -0.189840 | 0.714571 |
| `control_flare` | G16 | C13 | `proton_gt100` | 144 | -150 | -0.200313 | 0.700599 |
| `event_1` | G16 | C02 | `xrsb_flux` | 72 | -80 | 0.913233 | 0.349301 |
| `event_1` | G16 | C02 | `proton_gt10` | 72 | 160 | 0.467337 | 0.690619 |
| `event_1` | G16 | C02 | `proton_gt50` | 72 | -110 | -0.352891 | 0.149701 |
| `event_1` | G16 | C02 | `proton_gt100` | 72 | -110 | -0.416629 | 0.123752 |
| `event_1` | G16 | C13 | `xrsb_flux` | 144 | -170 | -0.230968 | 0.658683 |
| `event_1` | G16 | C13 | `proton_gt10` | 144 | 100 | -0.421947 | 0.668663 |
| `event_1` | G16 | C13 | `proton_gt50` | 144 | -180 | 0.349615 | 0.994012 |
| `event_1` | G16 | C13 | `proton_gt100` | 144 | -180 | 0.410009 | 0.800399 |
| `event_1` | G18 | C02 | `xrsb_flux` | 72 | -110 | 0.568352 | 1.000000 |
| `event_1` | G18 | C02 | `proton_gt10` | 72 | 110 | 0.792646 | 0.041916 |
| `event_1` | G18 | C02 | `proton_gt50` | 72 | 180 | 0.640257 | 0.586826 |
| `event_1` | G18 | C02 | `proton_gt100` | 72 | 180 | 0.575794 | 0.752495 |
| `event_1` | G18 | C13 | `xrsb_flux` | 144 | -70 | 0.185813 | 0.628743 |
| `event_1` | G18 | C13 | `proton_gt10` | 144 | 70 | -0.601699 | 0.157685 |
| `event_1` | G18 | C13 | `proton_gt50` | 144 | 180 | -0.543124 | 0.992016 |
| `event_1` | G18 | C13 | `proton_gt100` | 144 | 180 | -0.417739 | 0.906188 |
| `event_2` | G16 | C02 | `xrsb_flux` | 72 | 160 | 0.356496 | 0.359281 |
| `event_2` | G16 | C02 | `proton_gt10` | 72 | 60 | 0.871070 | 0.109780 |
| `event_2` | G16 | C02 | `proton_gt50` | 72 | 60 | 0.771990 | 0.121756 |
| `event_2` | G16 | C02 | `proton_gt100` | 72 | -40 | 0.385672 | 0.267465 |
| `event_2` | G16 | C13 | `xrsb_flux` | 144 | -120 | 0.275057 | 0.443114 |
| `event_2` | G16 | C13 | `proton_gt10` | 144 | 170 | 0.556372 | 0.874251 |
| `event_2` | G16 | C13 | `proton_gt50` | 144 | 170 | 0.615495 | 0.912176 |
| `event_2` | G16 | C13 | `proton_gt100` | 144 | -140 | 0.161804 | 0.668663 |
| `event_3` | G16 | C02 | `xrsb_flux` | 72 | -50 | 0.978289 | 0.115768 |
| `event_3` | G16 | C02 | `proton_gt10` | 72 | -180 | -0.517872 | 0.097804 |
| `event_3` | G16 | C02 | `proton_gt50` | 72 | -110 | -0.403539 | 0.133733 |
| `event_3` | G16 | C02 | `proton_gt100` | 72 | -40 | -0.397735 | 0.073852 |
| `event_3` | G16 | C13 | `xrsb_flux` | 142 | 0 | 0.104624 | 0.666667 |
| `event_3` | G16 | C13 | `proton_gt10` | 142 | -140 | 0.540059 | 0.497006 |
| `event_3` | G16 | C13 | `proton_gt50` | 142 | 20 | 0.504813 | 0.173653 |
| `event_3` | G16 | C13 | `proton_gt100` | 142 | 140 | 0.546340 | 0.311377 |

The smallest nominal p-value is 0.041916 (event_1 G18 C02 / `proton_gt10`, +110 minutes), but it does not meet a Bonferroni threshold of 0.05/48 ≈ 0.001042. The peak and p-value are additionally confounded by event_1's historical ROI. No generated result supports a confirmatory proton-causality claim.

### 4.5 Generated figure and table inventory

| Asset | Generated content |
| :--- | :--- |
| [Figure 1](../figures/figure_1_method_and_injection.png) | Stored ROI outline plus synthetic injection and nominal threshold-behavior illustration. |
| [Figure 2](../figures/figure_2_event1_timeseries.png) | Full fetched SWPC XRS/proton archive series with event_1 G16 C13 and nightside C02 outlier metrics. |
| [Figure 3](../figures/figure_3_event_comparison.png) | G16 C13 mean outlier rate by event with moving-block confidence intervals. |
| [Figure 4](../figures/figure_4_cross_validation_and_lags.png) | Event_1 C13 G16/G18 scan scatter and G16 C13 peak signed lag correlations. |
| [Table 1](#event-selection--empirical-space-weather-summary) | Configured events and exact archive-window XRS-B and reconstructed-proton maxima. |
| [Table 2](../data/exports/stats_summary.csv) | Machine-readable source for all 48 lag, CI, and circular-shift rows tabulated above. |

---

## 5. Discussion & Limitations

1. **Physical Interpretation:** Compare observed effect sizes against $>100\text{ MeV}$ (`event_1` GLE #74) vs. $>10\text{–}50\text{ MeV}$ (`event_3`) spectra to infer effective shielding cutoff energy on ABI focal planes, contrasted against the null response during `control_flare` (`X4.5`).
2. **Operational L1b Resilience vs. Residual Leakage:** Discuss how NOAA's on-board impulse rejection and L1b calibration/flagging behave during S2–S3 storms, framing any subtle/null `DQF == 0` signal rigorously via our synthetic detectability floor.
3. **Limitations & Scope:**
   - Off-disk space pixels are masked in L1b (`_FillValue = 4095`, `DQF = -1`); the analysis uses joint finite-Rad/DQF on-disk pixels. C02 contributes 72 SZA-classified nightside scans per complete 24-hour window; C13 uses all available scans.
   - Event_1 G16/G18 products and their 144 aligned pairs use the historical `[-95°, -85°]` longitude ROI, not the current `[-110°, -100°]` ROI. Both G18 event coverage and cross-platform conclusions are limited to event_1.
   - Event_3 C13 lacks two NOAA scans (`05:10Z`, `09:10Z`). The proton thresholds are reconstructed with channel interpolation and a high-energy extrapolation; no independent integral-flux validation or multiplicity adjustment is in the generated summary.
   - EUMETSAT MSG/HRSEVIRI (`EO:EUM:DAT:MSG:HRSEVIRI`, `IR_108` & `VIS006`) remains a diagnostic only; its archive access returned HTTP 403, so it is not part of the quantitative analysis.

### 5.4 Operational Space-Weather "Secondary Dosimeter" & Cloud-Mask Pre-Filter

Beyond retrospective storm forensics, the lightweight $3 \times 3$ local-median MAD filter operates in milliseconds per cropped ROI frame using only standard operational Level-1b radiances and `DQF` layers. Operational meteorological agencies (**NOAA/NESDIS** for GOES-R ABI and **EUMETSAT** for MSG/SEVIRI and MTG/FCI) can deploy this workflow in real time for two complementary operational functions:

1. **Zero-Hardware "Secondary Dosimeter" for Focal-Plane Single-Event Transients:** Continuous monitoring of nightside VNIR (`C02`) dark-target spike rates and connected-component streak morphology turns existing geostationary imaging focal planes into passive, distributed radiation-hit monitors at $L \approx 6.6$. Unlike dedicated space-weather instruments (`SEISS`/`SGPS`) mounted externally on the spacecraft bus, focal-plane spike telemetry measures ionizing particle penetration *directly inside the optical cryostat* after spacecraft shielding—requiring zero additional mass, power, or downlink bandwidth.
2. **Automated Level-1b/Level-2 Quality Pre-Filter During Severe SPEs:** Running the $>5\hat{\sigma}_{\text{MAD}}$ single-pixel and streak detector upstream of automated Level-2 retrievals provides an auxiliary transient-radiation flag prior to cloud-masking, convective overshooting-top detection, nighttime sea-surface temperature (SST) inversion, and numerical weather prediction (NWP) radiance assimilation—preventing unflagged cosmic-ray or SPE hits from masquerading as isolated cold cloud tops or sub-kilometer hot spots during extreme radiation storms.

---

## 6. Core References *(Verified Primary Literature & DOIs)*

1. **Schmit, T. J., Griffith, P., Gunshor, M. M., Daniels, J. M., Goodman, S. J., & Lebair, W. J. (2017).** A closer look at the ABI on the GOES-R series. *Bulletin of the American Meteorological Society*, 98(4), 681–698. https://doi.org/10.1175/BAMS-D-15-00230.1
2. **Kalluri, S., Alcala, C., Carr, J., Griffith, P., Lebair, W., Lindsey, D., Race, R., Wu, X., & Zierk, S. (2018).** From photons to pixels: Processing data from the Advanced Baseline Imager. *Remote Sensing*, 10(2), 177. https://doi.org/10.3390/rs10020177
3. **Woods, T. N., Eden, T., Eparvier, F. G., Jones, A. R., Woodraska, D. L., Chamberlin, P. C., & Machol, J. L. (2024).** GOES-R series X-Ray Sensor (XRS): 1. Design and pre-flight calibration. *Journal of Geophysical Research: Space Physics*, 129(9), e2024JA032925. https://doi.org/10.1029/2024JA032925
4. **Machol, J. L., Eparvier, F. G., Viereck, R. A., Woodraska, D. L., Snow, M., Thiemann, E., Woods, T. N., McClintock, W. E., Mueller, S., & Chamberlin, P. C. (2020).** GOES-R series solar X-ray and ultraviolet irradiance. In S. J. Goodman et al. (Eds.), *The GOES-R Series: A New Generation of Geostationary Environmental Satellites* (pp. 233–242). Elsevier. https://doi.org/10.1016/B978-0-12-814327-8.00019-6
5. **Boudouridis, A., Rodriguez, J. V., Kress, B. T., Dichter, B. K., & Onsager, T. G. (2020).** Development of a bowtie inversion technique for real-time processing of the GOES-16/-17 SEISS MPS-HI electron channels. *Space Weather*, 18(4), e2019SW002403. https://doi.org/10.1029/2019SW002403
6. **Hayakawa, H., Ebihara, Y., Mishev, A., Koldobskiy, S., Kusano, K., Bechet, S., Yashiro, S., Iwai, K., Shinbori, A., Menvielle, M., et al. (2025).** The solar and geomagnetic storms in May 2024: A flash data report. *The Astrophysical Journal*, 979(1), 49. https://doi.org/10.3847/1538-4357/ad9335
7. **Schmetz, J., Pili, P., Tjemkes, S., Just, D., Kerkmann, J., Rota, S., & Ratier, A. (2002).** An introduction to Meteosat Second Generation (MSG). *Bulletin of the American Meteorological Society*, 83(7), 977–992. https://doi.org/10.1175/1520-0477(2002)083<0977:AITMSG>2.3.CO;2
8. **Künsch, H. R. (1989).** The jackknife and the bootstrap for general stationary observations. *The Annals of Statistics*, 17(3), 1217–1241. https://doi.org/10.1214/aos/1176347265
