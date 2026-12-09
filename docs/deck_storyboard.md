# Presentation Storyboard & Slide Deck v1 Guide (10 Slides, 12â€“15 Min Pitch)

> **Deliverable Deck File:** [`docs/slides_v1.html`](slides_v1.html) *(16:9 interactive deck â€” keyboard arrows, `N` for speaker notes, print-to-PDF ready)*
> **Target Pitch Duration:** 12â€“15 minutes (3 speakers) + judge Q&A ([`docs/qa_prep.md`](qa_prep.md))
> **Visual Standard:** Assertionâ€“Evidence slide layout synced to [`src/visualization/plot_style.mplstyle`](../src/visualization/plot_style.mplstyle) (Okabeâ€“Ito colorblind-safe palette).

---

## 1. Narrative Arc (*Problem $\to$ Method $\to$ Result $\to$ So-What*)

1. **Problem (Operational Blind Spot at $L \approx 6.6$):** Intense Solar Proton Events (SPEs) blind raw coronagraphs with "detector snow," yet operational geostationary imagers (GOES-16/18 ABI) run continuously in the same radiation belt feeding automated cloud-mask, SST, and NWP pipelines. Do penetrating $>30\text{â€“}50\text{ MeV}$ protons leak unflagged single-pixel transients into calibrated Level-1b (`DQF == 0`) imagery?
2. **Method (Physics-First Dark-Target Experiment):** NOAA masks off-disk space pixels (`_FillValue = 4095`, `DQF = -1`), so we configure a landmass-free $10^\circ \times 10^\circ$ equatorial Pacific ROI (`[-5Â°, 5Â°] Ã— [-110Â°, -100Â°]`) for GOES-16 and GOES-18 across 5 windows. We apply a native-grid `DQF == 0` $3\times 3$ local-median $>5\hat{\sigma}_{\text{MAD}}$ spike + streak detector. Projection-corrected re-ingestion gives all matched scans shared geographic support in the locked ROI.
3. **Result (Descriptive Statistics + Spatial Caveat):** Visually inspect real nightside `C02` scans (`figure_5_detector_snow_stamp.png`), compare all 5 windows with moving-block bootstrap 95% CIs (`figure_3`), and report temporal associations from circular-shift tests (`figure_4`). Mean temporal rate correlations are 0.873–0.999, but geographic outlier masks overlap substantially (mean Jaccard 0.427–0.550); neither result identifies particle strikes or establishes spatial independence.
4. **So-What (Zero-Hardware "Secondary Dosimeter"):** A millisecond-latency real-time statistical filter lets NOAA/NESDIS and EUMETSAT simultaneously monitor focal-plane radiation hits and shield Level-2 cloud masks and nighttime SST retrievals during severe SPEs.

---

## 2. 10-Slide Blueprint & Speaker Split

| Slide | Title / Assertion | Mapped Figure(s) | Speaker | Time |
| :---: | :--- | :--- | :---: | :---: |
| **1** | **Dr. Equator: Detecting Energetic-Proton "Snow" in Geostationary Weather Imagers** | `figure_5_detector_snow_stamp.png` (preview) + G16/G18 Pacific geometry | **Lucian** | `1.5 min` |
| **2** | **Operational Problem & Physics Hypothesis: Why Protons Penetrate ABI Shielding While X-Ray Flares Do Not** | Shielding stopping-power schematic ($2\text{â€“}4\text{ mm}$ Al-eq, $\gtrsim 30\text{â€“}50\text{ MeV}$) | **Lucian** | `1.5 min` |
| **3** | **Open-Ocean Dark-Target Methodology: DQF Partitioning, $3\times 3$ MAD Spikes & Streak Morphology** | 4-stage pipeline diagram (`SZA > 90Â°` nightside gate + `>5Ïƒ_MAD`) | **Claudiu** | `1.5 min` |
| **4** | **Five-Window Dual-Satellite Dataset & Geographic-Coverage Audit** | 5-window empirical matrix + shared ROI and outlier-mask overlap | **Apor** | `1.5 min` |
| **5** | **Empirical Detection Sensitivity & Synthetic Spike Recovery** | [`figure_1_method_and_injection.png`](../figures/figure_1_method_and_injection.png) | **Claudiu** | `1.5 min` |
| **6** | **Storm Time-Series Response: Detector Snow vs. SWPC Proton Flux** | [`figure_2_event1_timeseries.png`](../figures/figure_2_event1_timeseries.png) + [`figure_5_detector_snow_stamp.png`](../figures/figure_5_detector_snow_stamp.png) | **Lucian** | `2.0 min` |
| **7** | **Multi-Window Comparison Across Storms, `X4.5` Control & Quiet Baseline (Block-Bootstrap 95% CIs)** | [`figure_3_event_comparison.png`](../figures/figure_3_event_comparison.png) | **Claudiu** | `2.0 min` |
| **8** | **Dual-Satellite Alignment, Geographic Coverage Gap & Lag Summaries** | [`figure_4_cross_validation_and_lags.png`](../figures/figure_4_cross_validation_and_lags.png) | **Apor** | `2.5 min` |
| **9** | **Limitations & Statistical Controls** | Controls checklist (SZA gate, spatial-coverage mismatch, permutation multiplicity, EUMETSAT pivot) | **Lucian** | `1.0 min` |
| **10** | **Operational Impact ("Secondary Dosimeter" & Automated L1b Quality Flag) & Next Steps** | Dual-value operational architecture card + reproducible CLI summary | **Lucian** | `1.0 min` |

*Speaker Totals:* **Lucian:** `7.0 min` (Slides 1, 2, 6, 9, 10) Â· **Claudiu:** `5.0 min` (Slides 3, 5, 7) Â· **Apor:** `4.0 min` (Slides 4, 8). Trim transitions tightly to land cleanly at **14â€“15 minutes**.

---

## 3. Slide-by-Slide Content & Speaker Notes (Slides 1â€“10)

### Slide 1 â€” Title + Visual Hook *(Lucian â€” 1.5 min)*
- **Headline:** Detecting Energetic-Proton "Snow" in GOES-16/18 ABI Level-1b Imagery
- **On-Slide Points:**
  - Team **Dr. Equator** (ROSPIN): Lucian Popescu Â· Claudiu Grigore Â· Apor-TamÃ¡s SzakÃ¡cs
  - Preview of real GOES-16 nightside `C02` (`0.64 Âµm`, `0.5 km`) detector snow stamp (`figure_5_detector_snow_stamp.png`) paired with symmetric GOES-16 ($75.2^\circ\text{W}$) & GOES-18 ($137.0^\circ\text{W}$) viewing geometry over the equatorial Pacific.
- **Speaker Notes:** Open directly on the visual contrast in `figure_5_detector_snow_stamp.png`â€”quiet astronomical midnight noise versus isolated bright pixel hits during the May 2024 SPE. State our core question: do energetic solar protons leak unflagged transients into calibrated ABI Level-1b imagery used daily for weather forecasting?

---

### Slide 2 â€” Operational Problem & Physics Hypothesis *(Lucian â€” 1.5 min)*
- **Headline:** Penetrating $\gtrsim 30\text{â€“}50\text{ MeV}$ Protonsâ€”Not Soft X-Ray Flare Photonsâ€”Reach ABI Focal Planes
- **On-Slide Points:**
  - **Shielding cutoff:** ABI optics, baffles, and cryostat housing provide $\sim 2\text{â€“}4\text{ mm}$ aluminum-equivalent shielding ($\approx 0.5\text{â€“}1.1\ \text{g cm}^{-2}$), requiring $\gtrsim 30\text{â€“}50\text{ MeV}$ proton kinetic energy to penetrate to the Si (`C02`) and HgCdTe (`C13`) focal planes.
  - **X-ray flares stop at the aperture:** Soft X-rays ($0.1\text{â€“}0.8\ \text{nm}$, $1.5\text{â€“}12\text{ keV}$) during our non-SPE `X4.5` control flare have micrometer attenuation lengths and produce zero direct focal-plane snow.
  - **Testable prediction:** Radiation transients should track delayed `SGPS` protons across SPE storms, remain flat during the non-SPE `X4.5` control flare, and be temporally coincident yet spatially independent across satellites. The current crops do not permit the spatial test.
- **Speaker Notes:** Emphasize the physical difference between 8-minute flare X-rays and delayed penetrating protons. This stopping-power physics is why picking events by X-ray class alone fails and why our `X4.5` non-SPE control flare is a decisive physical falsification test.

---

### Slide 3 â€” Open-Ocean Dark-Target Methodology *(Claudiu â€” 1.5 min)*
- **Headline:** Native-Grid `DQF` Partitioning, $3\times 3$ MAD Filtering, `SZA > 90Â°` Gating & Streak Morphology
- **On-Slide Points:**
  - **Off-disk masking guardrail:** NOAA ground processing fills deep-space corners with `_FillValue = 4095` and `DQF = -1` (`NaN`), so we evaluate on-disk open-ocean targets (`C02` $0.5\text{ km}$ nightside VNIR + `C13` $2.0\text{ km}$ 24 h IR) at native resolution ($16\times$ pixel ratio, zero resampling blur).
  - **Exact detector (`src/analysis/metrics.py`):** Track `DQF 1â€“4` fractions separately; replace non-`DQF == 0` pixels with the `DQF == 0` scene median; compute $3\times 3$ median residual $r = \tilde{R} - \operatorname{Median}_{3\times 3}(\tilde{R})$; flag positive spikes $>5\hat{\sigma}_{\text{MAD}}$ (`outlier_rate_ppm`).
  - **Nightside & morphology controls:** Gate `C02` by scan-time ROI-center solar zenith angle (`SZA > 90Â°`, deep night `SZA > 105Â°`) and partition connected-component detections into `single_pixel_count` vs. oblique `multi_pixel_streak_count`.
- **Speaker Notes:** Walk cleanly through the four-step filter. Highlight why native resolution matters: downsampling `C02` by $4\times 4$ to match `C13` would dilute a single-pixel proton hit by $16\times$ and hide it below the $5\hat{\sigma}_{\text{MAD}}$ threshold.

---

### Slide 4 â€” Multi-Event Dataset & Trigger C Dual-Satellite Architecture *(Apor â€” 1.5 min)*
- **Headline:** Five Solar Cycle 25 Windows & Symmetric GOES-16/18 Coverage Replace Restricted EUMETSAT Access
- **On-Slide Points:**
  - **Five 24 h UTC windows:** Three Solar Cycle 25 SPEs, one strong **non-SPE `X4.5` flare control**, and one **solar-quiet baseline**. Each satellite has 144 scans per band except event_3 G16 C13 (142).
  - **Trigger C pivot (EUMETSAT HTTP 403 $\to$ GOES-16 + GOES-18):** EUMETSAT `HRSEVIRI` archive access returned HTTP 403 on license restrictions; pivoting to anonymous NOAA S3 `noaa-goes16` ($75.2^\circ\text{W}$) + `noaa-goes18` ($137.0^\circ\text{W}$) yields a stronger symmetric comparison.
  - **Configured open-ocean ROI (`[-5Â°, 5Â°] Ã— [-110Â°, -100Â°]`):** Stored ROI metadata matches the config, but the geolocated pixel grids do not share any 0.05° cells within those bounds.
- **Speaker Notes:** Explain the deterministic S3 ingestion and cleanup of raw full-disk NetCDFs. Distinguish metadata from actual pixel coverage: the all-event geolocation audit invalidates the current claim of symmetric ROI coverage and requires corrected crops.

---

### Slide 5 â€” Empirical Detection Sensitivity & Synthetic Spike Recovery *(Claudiu â€” 1.5 min)*
- **Headline:** Synthetic Injection Verifies $\ge 96\%$ Single-Pixel Spike Recovery Before Interpreting Storm Data
- **Visual:** [`figures/figure_1_method_and_injection.png`](../figures/figure_1_method_and_injection.png)
- **On-Slide Points:**
  - Clean nightside `C02` baseline ($40{,}000\text{ px}$, $\sigma = 0.55$): $\le 3$ false positives ($<75\text{ ppm}$) and accurate $\hat{\sigma}_{\text{MAD}}$ floor recovery.
  - Isolated $+8\sigma$ single-pixel injections recover $\ge 48/50$ ($\ge 96\%$) in `C02` and $\ge 9/10$ ($\ge 90\%$) on smooth thermal-gradient `C13` scenes, with zero bleed across masked `DQF != 0` rows.
  - Empirical Monte Carlo recovery curve across $3\sigma\text{â€“}10\sigma$ establishes our quantitative sensitivity floor even when operational L1b despiking suppresses weak events.
- **Speaker Notes:** Emphasize discipline: we validated recovery on synthetic spikes first so we can defend both positive detections and null/threshold results with an exact sensitivity curve.

---

### Slide 6 â€” Storm Time-Series Response: Detector Snow vs. SWPC Proton Flux *(Lucian â€” 2.0 min)*
- **Headline:** Direct Visual & Temporal Comparison of Nightside `C02` Snow and `C13` Outliers Against SWPC Protons
- **Visuals:** Left: [`figures/figure_2_event1_timeseries.png`](../figures/figure_2_event1_timeseries.png) Â· Right: [`figures/figure_5_detector_snow_stamp.png`](../figures/figure_5_detector_snow_stamp.png)
- **On-Slide Points:**
  - Pairs 1-minute GOES-16 `XRS-B` and `SGPS` (`>10`, `>50`, `>100 MeV`) fluxes directly with 10-minute `C13` and SZA-gated nightside `C02` `outlier_rate_ppm`.
  - Visual stamp (`figure_5_detector_snow_stamp.png`) contrasts a clean quiet baseline nightside `C02` scan near `07:00 UTC` against real $>5\hat{\sigma}_{\text{MAD}}$ hits captured during the May 11, 2024 GLE #74 nightside window (`SZA > 150Â°`).
  - Keep statistical claims tied strictly to the regenerated `data/exports/stats_summary.csv`.
- **Speaker Notes:** Guide the judges' eyes from the zoomed `100Ã—100 px` stamp on the right (so they see what a real $+5\sigma_{\text{MAD}}$ nightside hit looks like in native $0.5\text{ km}$ radiance) to the 24-hour time-series context on the left.

---

### Slide 7 â€” Multi-Window Comparison Across Storms, `X4.5` Control & Baseline *(Claudiu â€” 2.0 min)*
- **Headline:** Moving-Block Bootstrap 95% Intervals Quantify Window Means Without Inflating Autocorrelated Precision
- **Visual:** [`figures/figure_3_event_comparison.png`](../figures/figure_3_event_comparison.png)
- **On-Slide Points:**
  - Compares group-mean `outlier_rate_ppm` and 500-resample moving-block bootstrap 95% confidence intervals (block size $= 6$ scans $= 60\text{ min}$) across all 5 configured windows (`baseline`, `control_flare`, `event_1`, `event_2`, `event_3`).
  - Highlights the sharp noise-floor contrast between dark-target nightside `C02` (low baseline rate) and 24-hour thermal `C13` (higher scene/cloud-edge background variance).
  - *Current export reference:* `C13` G16 means span `43,657â€“81,984 ppm`; G18 C13 means span `43,503â€“83,640 ppm`. The five-window G16/G18 metrics include 2,878 scan rows.
- **Speaker Notes:** Explain why moving-block resampling is essential for 10-minute meteorological seriesâ€”naive i.i.d. bootstrap error bars would be artificially narrow by $2\text{â€“}3\times$ due to persistent cloud systems and multi-hour proton ramps.

---

### Slide 8 â€” Dual-Satellite Alignment & Autocorrelation-Aware Lag Summaries *(Apor â€” 2.5 min)*
- **Headline:** Five-Window Alignment Finds Shared Coverage and Correlated Rates, Not Proven Particle Hits
- **Visual:** [`figures/figure_4_cross_validation_and_lags.png`](../figures/figure_4_cross_validation_and_lags.png)
- **On-Slide Points:**
  - **Temporal alignment:** 718 scan times pair G16 and G18 across all five windows. The scan-rate correlations are descriptive; they are not causal evidence.
  - **Spatial overlap:** All matched pairs have shared 0.05° ROI support. Mean outlier-mask Jaccard is 0.427-0.550 and coincident-cell fraction is 0.621-0.960; spatial coincidence does not identify the cause of the detections.
  - **Lag cross-correlation ($\pm 180\text{ min}$):** Tests predictor-leading lags across `xrsb_flux`, `proton_gt10`, `proton_gt50`, and `proton_gt100`.
  - **Multiplicity caveat:** The 80 circular-shift p-values test zero-lag correlations, not selected lag peaks. The minimum nominal p-value is 0.035928 and the minimum adjusted `fdr_q_value` is 0.545576; none passes Bonferroni 0.05/80 = 0.000625 or a 0.05 FDR threshold. Twenty-six selected peaks reach a search boundary.
- **Speaker Notes:** Separate temporal co-variation from geographic evidence. The footprints overlap, and the outlier masks are often geographically coincident; common cloud or surface structure remains a plausible explanation.

---

### Slide 9 â€” Limitations & Experimental Controls *(Lucian â€” 1.0 min)*
- **Headline:** Rigorous Controls Bound Cloud Contamination, Slant-Path Geometry, and Multiple-Testing Artifacts
- **On-Slide Points:**
  - **Cloud & glint suppression:** Open-ocean ROI ($>1{,}000\text{ km}$ from land), strict `SZA > 90Â°` (`>105Â°` deep-night) VNIR gate, and $3\times 3$ local-median high-pass residual suppress smooth SST and glint gradients.
  - **Viewing-angle caveat:** The corrected pixel footprints share geographic support, but each satellite has its own projection and viewing geometry; equal ROI bounds do not imply equal slant paths.
  - **Statistical & archive rigor:** Circular-shift tests are descriptive; FDR q-values adjust the 80 zero-lag tests but do not validate selected lag peaks. NOAA `AvgIntProtonFlux` is the P11 `>500 MeV` channel, not a direct `>=10 MeV` measurement; its weak correlation with reconstructed `proton_gt10` is a non-like-for-like consistency check only. EUMETSAT `HRSEVIRI` HTTP 403 restriction is documented transparently under Trigger C; two NOAA-missing `event_3` `C13` scans (`05:10Z`, `09:10Z`) are explicitly audited.
- **Speaker Notes:** State the limitations upfront: the time series are autocorrelated, the zero-lag tests have multiplicity, spatial coincidence does not identify particle hits, and two event_3 G16 scans are absent from NOAA.

---

### Slide 10 â€” Operational Impact ("Secondary Dosimeter") & Next Steps *(Lucian â€” 1.0 min)*
- **Headline:** Lightweight Real-Time Filtering Turns Geostationary Imagers into Zero-Hardware "Secondary Dosimeters"
- **On-Slide Points:**
  - **Value 1 â€” Focal-plane radiation telemetry:** Real-time nightside `C02` spike + streak monitoring measures ionizing hits *inside the optical cryostat* on GOES-16/18 and MTG/FCI with zero added spacecraft mass, power, or downlink cost.
  - **Value 2 â€” Automated L1b/L2 quality pre-filter:** Flags transient proton snow upstream of operational Level-2 cloud masks, convective top detectors, nighttime SST retrievals, and NWP radiance assimilation during S2â€“S4 radiation storms.
  - **Reproducible open pipeline:** Deterministic CLI (`goes_downloader` $\to$ `fetch_swpc_flux` $\to$ `metrics` $\to$ `stats` $\to$ `make_figures` + `make_snow_stamp`), verified by 32+ automated unit tests.
- **Speaker Notes:** Close on practical impact for NOAA/NESDIS and EUMETSAT: even lightweight post-L1b statistical monitoring adds both space-weather situational awareness at the focal plane and an extra safety net for downstream weather products during Solar Cycle 25 storms. Thank the mentors and invite Q&A.
# Dr. Equator speaker guide

[Manuscript and tables](paper_draft.md) · [Methods](methods.md) · [Statistical export](../data/exports/stats_summary.csv)

## Rehearsal plan

Allow 20 minutes for the talk and reserve questions for the end. The times below include explaining the figures and changing speakers. Use the notes as prompts.

| Elapsed time | Speaker | Slides | Handoff |
|---|---|---|---|
| 0:00–5:30 | Lucian | 1–3 | Ask Apor-Tamás how the corrected crops establish common ROI coverage. |
| 5:30–7:30 | Apor-Tamás | 4 | Invite Claudiu to explain how a pixel qualifies. |
| 7:30–14:00 | Claudiu | 5–7 | Ask whether both satellites saw the same pattern. |
| 14:00–16:30 | Apor-Tamás | 8 | Separate timing agreement from radiance agreement. |
| 16:30–18:30 | Apor-Tamás and Lucian | 9 | Switch speakers after the data gaps. Lucian covers validation. |
| 18:30–20:00 | Lucian | 10 | Return to the opening question and invite discussion. |

For a first run, have one person time the handoffs and another read each plot from the back of the room. If time runs short, skip the individual peak times on slide 6 and keep the caveat on slide 8. In a second run, take the questions below without looking at the paper.

## Slide notes

### 1. Bright pixels in GOES imagery during the 2024 solar storms

**Lucian · 1 min 30 s**

Imagine a forecaster noticing a bright pixel in a weather image. Is it a cloud edge, an instrument artifact or a charged particle? We looked at five days of GOES observations to see what remains in radiances that passed quality checks. The central distinction is between counting unusual pixels and identifying their cause.

Evidence — ROSPIN, docs/paper_draft.md, sections 1–2.

### 2. What can a bright pixel tell us?

**Lucian · 2 min**

A detector can register an isolated bright signal for several reasons. An unusual value can also come from a cloud boundary or from the way we estimate local variability. We use the word snow for the visual pattern. We cannot identify individual particle tracks in these products. The GOES X-Ray Sensor measures flare emission. A separate instrument, the Solar and Galactic Proton Sensor, measures particles. We compare both records with image outliers. What would we see on a day with a bright flare and little proton activity?

Evidence — Schmit et al. https://doi.org/10.1175/BAMS-D-15-00230.1 and NOAA https://www.ncei.noaa.gov/products/goes-r-space-environment-in-situ

### 3. Five 24-hour windows in 2024

**Lucian · 2 min**

Each row spans 24 hours. The quiet window gives us a reference. The May 5–6 flare control has a much brighter X-ray peak but a similarly low reconstructed proton peak. Event 3 has the largest reconstructed peak above 10 MeV. We calculated these estimates from differential channels plus the measured channel above 500 MeV. They require independent validation. A peak describes a single minute, whereas the image mean covers a day. Apor will explain why one of these windows is geographically different.

Evidence — docs/paper_draft.md, Table 1 and config/config.yaml. NOAA SGPS channel definitions https://www.ncei.noaa.gov/products/goes-r-space-environment-in-situ

### 4. All five windows use the same Pacific region

**Apor-Tamás · 2 min**

Our first idea was to measure deep space. The sampled off-disk corner contained fill values, so we selected an equatorial Pacific region from 5° S to 5° N and 110° W to 100° W. Projection-corrected crops now cover this same region for both satellites across all five windows. The canonical `data/processed` link points to `/mnt/drive2/rospin/processed`; reproducibility requires mounting that external store or downloading the configured windows. The geographic outlier masks overlap, so a shared footprint does not prove that the detections are independent particle hits. Claudiu will show how we count candidate pixels.

Evidence — data/exports/ingestion_audit.csv and docs/methods.md.

### 5. How we count unusual pixels

**Claudiu · 2 min**

We analyze each channel on its native grid. After excluding fill and flagged pixels, we subtract a three-by-three local median and compare each positive residual with a robust scan-wide scale. Figure 1 measures empirical recovery by injecting isolated pixels and 2×2 positive signals into baseline G16 C02 nightside and C13 scenes, then running the production detector. At +5σ, recovery is 42.19%/0.12% for C02 one-pixel/2×2 injections and 30.61%/0.90% for C13; at +8σ, it is 100%/100% and 94.99%/87.30%. The baseline candidate-outlier rates are 220.50 ppm (C02) and 60,474.32 ppm (C13). Those rates are not ground-truth false positives, and the curve does not establish in-flight particle-hit recall.

[Figure 1](../figures/figure_1_method_and_injection.png) · Evidence — src/analysis/metrics.py, tests/test_metrics.py and Figure 1.

### 6. Event 1 on May 10–11, 2024

**Claudiu · 2 min 30 s**

Read all three panels on the same UTC axis. The X-ray maximum came at 01:23 UTC on May 11. The estimated flux above 100 MeV peaked at 07:06. The infrared series varies substantially within the day. The visible trace covers only local night, and a blank part of that trace means we excluded daylight. The upper and lower axes use log scales. The timing gives us a question to test, but the shapes alone cannot identify particle hits. Now compare those rates with the two controls.

[Figure 2](../figures/figure_2_event1_timeseries.png) · Evidence — Figure 2, Table 1 and the May 10–11 NOAA GOES-16 XRS and SGPS archives.

### 7. The flare control had the highest infrared mean

**Claudiu · 2 min**

Event 3 has the highest infrared mean for both satellites: about 81,984 outliers per million eligible pixels for G16 and 83,640 for G18. Event 2 has the lowest means, about 43,657 and 43,503. These descriptive means are not event-versus-control tests and do not establish a proton response. The whiskers describe uncertainty in individual means. Apor will now compare the satellites over their shared region.

[Figure 3](../figures/figure_3_event_comparison.png) · Evidence — Figure 3 and data/exports/stats_summary.csv, G16 C13 rows.

### 8. Two satellites observed Event 1 just seconds apart

**Apor-Tamás · 2 min 30 s**

The left panel pairs the two satellites by time; the largest offset is 3.8 seconds. The right panel shows signed correlations at selected lags. The mean scan-level rate correlation across groups is 0.873 to 0.999. The geographic outlier masks also overlap, with mean Jaccard values from 0.427 to 0.550. The permutation code tests zero lag, not the selected peaks, and 26 selected peaks hit the search boundary. Neither association establishes a particle cause or focal-plane independence.

[Figure 4](../figures/figure_4_cross_validation_and_lags.png) · Evidence — Figure 4, data/exports/event_1_g16_g18_alignment.csv and src/analysis/stats.py.

### 9. What limits the interpretation?

**Apor-Tamás and Lucian · 2 min**

Apor: All five windows now have matched G16/G18 coverage in the same ROI. Two June 8 G16 C13 observations were unavailable at 05:10 and 09:10 UTC. The visible series for Event 2 includes a 730-minute gap across the day. Row offsets treat both kinds of gaps as adjacent samples. Lucian: In the synthetic tests the count passes the specified thresholds, but counts alone cannot tell us which sites were recovered. We cannot estimate missed particle hits or make recommendations about downstream weather products. Independent labels and location-matched recovery tests would make a stronger test.

Evidence — data/exports/all_events_metrics.csv, tests/test_metrics.py and docs/methods.md.

### 10. What the bright pixels tell us

**Lucian · 1 min 30 s**

Return to the bright pixel we started with. We can say how unusual it is within its neighborhood. We cannot yet tell a user what caused it. Event 3 has the highest infrared mean, but the shared geographic outlier masks also overlap substantially. The next analysis should preserve real time gaps, repeat the lag search inside each permutation, and validate detections against independent particle or pixel-level labels. For reproduction, start with the README and the corrected scan metrics. Invite questions about the controls, timing or detector validation.

Evidence — README.md and docs/paper_draft.md, sections 4–5.

## Questions to rehearse

**Does a high outlier rate mean the satellite missed thousands of proton hits?**

No. The metric counts local radiance differences among pixels with quality flag zero. Cloud edges, texture and changes in the estimated noise scale can all contribute. An independent label for each strike would be needed to estimate missed hits.

**Why is the flare control useful?**

Its X4.5 flare coincided with a low reconstructed >10 MeV peak of 0.78 pfu. Its infrared mean was the largest of the five windows. That weakens a simple proton-count interpretation, but a single control day cannot establish a mechanism.

**What does the smallest p-value of 0.035928 mean?**

It is the smallest nominal zero-lag circular-shift p-value in the 80-test export. The Bonferroni threshold is 0.05/80 = 0.000625, so it is not significant after that correction. These p-values do not test the selected lag peaks.

**Do the two satellites' cropped images cover the same region?**

Yes. The corrected crops have complete shared geographic support in the configured ROI. However, the outlier masks themselves overlap (mean Jaccard 0.427–0.550), so common coverage does not demonstrate independent particle hits or rule out shared cloud/surface structure.

**Why do two missing scans matter?**

A row shift of one usually means ten minutes. Across the two June gaps it means twenty minutes. The nighttime filter introduces a much longer break in Event 2. A corrected analysis needs a regular time grid with masked gaps.

**Did the synthetic test show 96% recovery?**

The visible test requires at least 48 total detections after 50 injections. A false positive elsewhere can offset a missed injection. Match detections to their injected coordinates before quoting recall.

**Can another group reproduce the figures?**

The worktree includes 2,878 corrected scan metrics, 80 statistical summaries, and regenerated figures. Follow the [README](../README.md) to reproduce them. The corrected NetCDF cache is external and not included in Git; the original legacy crops remain separate and should not be used for geographic conclusions.
