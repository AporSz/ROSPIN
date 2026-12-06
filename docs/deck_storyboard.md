# Presentation Storyboard, 10-Slide Blueprint & Slides 1–5 Draft

> **Target Duration:** 20 minutes (3 speakers, ~6.5 min each) + mentor Q&A  
> **Visual Standard:** Assertion–Evidence slide layout; all charts styled via [`src/visualization/plot_style.mplstyle`](../src/visualization/plot_style.mplstyle) (Okabe–Ito colorblind-safe palette).

---

## 1. Narrative Storyboard (*Problem $\to$ Method $\to$ Result $\to$ So-What*)

1. **Problem (The Operational Blind Spot):**
   - Space-weather coronagraphs (e.g., SOHO/LASCO) are famously blinded by "CCD snow" during Solar Proton Events (SPEs). Meanwhile, operational geostationary weather satellites (GOES-16/18 ABI) sit directly in the $L \approx 6.6$ radiation environment while feeding automated cloud, fire, and sea-surface temperature (SST) pipelines.
   - Do penetrating $>10\text{–}100\text{ MeV}$ protons leak unflagged single-pixel spikes into calibrated ABI Level-1b (`DQF == 0`) user imagery, or do on-board/ground filters catch them?
2. **Method (Turning an Early Failure into a Clean Natural Experiment):**
   - *Diagnostic pivot:* Deep-space pixels outside Earth's limb in `ABI-L1b-RadF` are deterministically masked by NOAA ground processing (`_FillValue = 4095`, `DQF = -1` $\to$ `NaN`).
   - *Dual-band dark-target solution:* Pair $0.5\text{ km}$ SZA-classified nightside visible (`C02`) with 24-hour $2.0\text{ km}$ IR (`C13`) over the current `[-5°, 5°] × [-110°, -100°]` ROI. Historical event_1 G16/G18 products instead use `[-5°, 5°] × [-95°, -85°]`; do not present those scans as the current symmetric ROI.
   - *Causal controls & synthetic calibration:* Separate penetrating protons from prompt 8-minute flare X-rays using two major 2024 SPEs (`event_1` GLE #74, `event_3` June S3), an `X8.7` SEP-tail window (`event_2`), a strong **non-SPE `X4.5` flare negative control** (`control_flare`), and a quiet `baseline`—validated first by $\ge 96\%$ recovery on injected $+8\sigma$ synthetic snow.
3. **Result (Exploratory, Not Confirmatory):**
   - The generated metric export contains 1,726 scans and the statistics export has 48 rows. The smallest nominal circular-shift p-value is 0.041916 (event_1 G18 C02 vs. reconstructed `proton_gt10`, +110 min, $r=0.792646$, n=72); it is one of 48 unadjusted tests and is confounded by event_1's historical ROI. No calibrated physical leakage bound was generated.
4. **So-What (Actionable Takeaway for Satellite & Downstream Users):**
   - Provides empirical radiation-storm reliability benchmarks (and `DQF` sufficiency guidance) for operational L1b/L2 weather retrieval consumers during Solar Cycle 25 maxima.

---

## 2. Visual Style & Slide Deck Outline (10 Slides)

### Deck Visual Tokens (Synced with `plot_style.mplstyle`)
- **Canvas:** 16:9 widescreen, crisp white background (`#FFFFFF`), dark charcoal body text (`#1F2328`), assertion headline at top ($24\text{–}26\text{ pt}$ bold, max 2 lines).
- **Semantic Color Mapping (Okabe–Ito):**
  - `XRS-B` X-ray flare flux: Vermilion `#D55E00`
  - `SGPS` $>10\text{ MeV}$ / $>50\text{ MeV}$ / $>100\text{ MeV}$ protons: Orange `#E69F00`, Sky Blue `#56B4E9`, Reddish Purple `#CC79A7`
  - `C02` ($0.5\text{ km}$ nightside VNIR): Deep Blue `#0072B2`
  - `C13` ($2.0\text{ km}$ clean IR) & MAD noise floor: Bluish Green `#009E73`
  - `DQF != 0` flagged fraction / reference thresholds: Charcoal `#000000` / Muted Gray `#7F7F7F`

### 10-Slide Blueprint & Speaker Allocation

| Slide | Section | Assertion Title | Primary Visual | Presenter & Time |
| :---: | :--- | :--- | :--- | :---: |
| **1** | Intro | **Dr. Equator: Quantifying Energetic-Proton "Snow" in Geostationary Weather Imagers** | Split hero graphic: SOHO proton snowstorm and a Pacific-viewing schematic; label the distinct event_1 historical ROI | **Lucian** (`1.5 min`) |
| **2** | Problem | **Penetrating Protons—Not Prompt Flare X-Rays—Threaten Geostationary Focal Planes** | Schematic timeline: 8 min X-ray photons vs. delayed $>10\text{–}100\text{ MeV}$ SEP protons hitting ABI `L1b` | **Lucian** (`2.0 min`) |
| **3** | Design | **A Controlled 2024 Experiment Separates Proton Bombardment from Solar Flare Illumination** | 5-row empirical event matrix (`event_1`–`3`, `control_flare` `X4.5`, `baseline`) with verified GOES-16 fluxes | **Lucian** (`2.0 min`) |
| **4** | Data & ROI | **Masked Off-Disk L1b Space Pixels Motivate Our Dual-Band Ocean Dark Target** | Diagnostic callout (`_FillValue=4095, DQF=-1`) + map distinguishing current and historical event_1 ROIs | **Apor-Tamás** (`2.0 min`) |
| **5** | Detector | **Native-Grid $3\times 3$ MAD Filtering Detects Synthetic Single-Pixel Spikes Without Resampling Blur** | Pipeline flowchart + synthetic $+8\sigma$ injection and nominal threshold figure | **Claudiu** (`2.0 min`) |
| **6** | Results I | **Event 1 (May 2024 GLE #74): Exploratory ABI Metrics and Proton-Lag Tests** | Figure 2: three panels with XRS-B, SWPC proton series, and G16 `C02`/`C13` outlier rates | **Claudiu** (`2.5 min`) |
| **7** | Results II | **Five-Window G16 C13 Means with Wide Block-Bootstrap Intervals** | Figure 3: G16 C13 group mean `outlier_rate_ppm` and moving-block 95% CIs (not DQF or between-event contrasts) | **Claudiu** (`2.0 min`) |
| **8** | Cross-Val | **Event_1 GOES-16/18 Pairing and Exploratory Lag Tests** | Figure 4: event_1 C13 paired scatter plus G16 C13 peak correlations; 144 pairs, historical ROI | **Apor-Tamás** (`2.5 min`) |
| **9** | Discussion | **Measurement Limits, Synthetic Tests & Archive Scope** | Figure 1 nominal threshold illustration plus explicit data/method limitations; do not state a physical detectability bound | **Apor-Tamás / Lucian** (`2.0 min`) |
| **10** | Summary | **Conclusions: Verified Pipeline, Key Findings & Takeaways for Space-Weather Operations** | 3 concise takeaway cards + reproducible open-source pipeline summary | **Lucian** (`1.5 min`) |

---

## 3. Slide 1–5 Content and Speaker Notes

### Slide 1 — Title & Framing
- **Headline:** Quantifying Energetic-Proton "Detector Snow" in GOES-16/18 ABI Level-1b Imagery During the 2024 Solar Storms
- **On-Slide Text:**
  - **Team Dr. Equator (ROSPIN):** Lucian Popescu · Claudiu Grigore · Apor-Tamás Szakács
  - **Core Question:** When extreme Solar Proton Events hit geostationary orbit, how much single-pixel radiation noise ("snow") leaks unflagged into operational meteorological imagery?
  - **Platforms:** NOAA GOES-16 ($75.2^\circ\text{W}$) & GOES-18 ($137.2^\circ\text{W}$) ABI `L1b-RadF` · GOES L2 `XRS` & `SGPS` · EUMETSAT MSG/SEVIRI diagnostic
- **Visual Layout:** Left: iconic coronagraph proton "snowstorm" inset illustrating raw SEU streaks; Right: clean orbital geometry sketch showing GOES-16 and GOES-18 co-observing the equatorial Pacific ROI at $L \approx 6.6$.
- **Speaker Notes *(~1.5 min — Lucian)*:**
  > Introduce the project motivation. During the historic May and June 2024 Solar Cycle 25 storms, geostationary satellites experienced intense energetic proton fluxes. While raw scientific cameras show dramatic "snow," meteorologists and downstream ML/retrieval pipelines consume calibrated GOES ABI Level-1b products. We built a reproducible pipeline to test whether operational Data Quality Flags (`DQF`) catch every proton hit—or whether unflagged spikes leak into `DQF = 0` science pixels.

---

### Slide 2 — Physical Mechanism & Operational Problem
- **Headline:** Penetrating Protons—Not Prompt 8-Minute Flare X-Rays—Are the Physical Driver of Detector Snow
- **On-Slide Bullets (max 3):**
  - **Prompt Flare X-Rays (`XRS`, $\Delta t \approx 8\text{ min}$):** Electromagnetic photons ionize the sunlit ionosphere but cannot penetrate ABI cryostat shielding or create isolated nightside pixel spikes.
  - **Solar Energetic Protons (`SGPS`, $\Delta t \approx 20\text{ min–hours}$):** Relativistic $>50\text{–}100\text{ MeV}$ protons punch through spacecraft shielding, depositing localized electron–hole charge (SEUs) in single VNIR/IR pixels.
  - **Operational Stakes:** Unflagged bright spikes in `C02` ($0.64\ \mu\text{m}$) or `C13` ($10.3\ \mu\text{m}$) can mimic sub-kilometer cloud edges, hot spots, or perturb local radiance statistics.
- **Visual Layout:** Two-track propagation timeline from Sun to GOES ($35{,}786\text{ km}$): top track shows straight-line `XRS-B` photon wave ($8.3\text{ min}$, blocked by baffle/nightside); bottom track shows Parker-spiral $>10\text{–}100\text{ MeV}$ protons penetrating detector focal plane $\to$ isolated bright pixel in a $3\times 3$ neighborhood.
- **Speaker Notes *(~2.0 min — Lucian)*:**
  > Emphasize our primary physics guardrail: flare class (`X` vs. `M`) measures X-ray photons, *not* particle radiation at Earth. An X-flare on the poorly connected eastern solar limb can produce zero protons at GOES, whereas an M-flare on the magnetically connected western hemisphere can drive an S3 proton storm. That distinction dictates both our predictor choice (`SGPS` integral protons alongside `XRS-B`) and our negative-control design on Slide 3.

---

### Slide 3 — Research Questions & Controlled 2024 Event Matrix
- **Headline:** Five 24-Hour Windows Separate Relativistic Protons, High-Fluence Protons, and Pure X-Ray Flares
- **On-Slide Table (Empirically Verified from GOES-16 L2 `XRS` & `SGPS`):**

| Window (`24 h UTC`) | Experimental Role | Flare Peak (`XRS-B`) | `>10 MeV` Peak | `>100 MeV` Peak |
| :--- | :--- | :---: | :---: | :---: |
| **`event_1`** (`May 10–11`) | **GLE #74 event window** | `X5.8` (`01:23Z`) | `324.041` (window start) | `6.64780` (`07:06Z`) |
| **`event_3`** (`Jun 08–09`) | **June SPE window** | `M9.8` (`01:49Z`) | `942.373` (`09:19Z`) | `13.8451` (`06:36Z`) |
| **`event_2`** (`May 14–15`) | **X8.7 flare + SEP window** | `X8.7` (`16:51Z`) | `101.207` (`12:01Z`) | `0.380554` (`17:14Z`) |
| **`control_flare`** (`May 05–06`) | **Non-SPE flare control window** | `X4.5` (`06:35Z`) | `0.782509` (`16:50Z`) | `0.351270` (`06:24Z`) |
| **`baseline`** (`May 01–02`) | **Pre-storm quiet control** | `M1.9` (`22:31Z`) | `0.885646` (`22:55Z`) | `0.356183` (`May 02 10:17Z`) |

- **Proton-value caveat:** `>10`, `>50`, and `>100 MeV` values are reconstructed from SGPS differential channels plus the measured `>500 MeV` channel; these are estimates, not NOAA alert-channel values. Use [`paper_draft.md`](paper_draft.md) Table 1 for all peak times and `>50 MeV` maxima.
- **Processed scans (C02 / C13):** `baseline` G16 144/144; `control_flare` G16 144/144; `event_1` G16 and G18 144/144 each; `event_2` G16 144/144; `event_3` G16 144/142. G18 was not ingested for the other windows.
- **Bottom Callout — Coverage caveat:** Event_3 C13 is missing `05:10Z` and `09:10Z`; event_1 G16/G18 have historical longitude bounds `[-95,-85]`, unlike the current `[-110,-100]` ROI.
- **Speaker Notes *(~2.0 min — Lucian)*:**
  > These event windows are controlled comparisons, not proof of causality. State explicitly that the proton integral values are reconstructed estimates, that the two event_3 C13 cadences are unavailable, and that GOES-18 coverage is limited to event_1.

---

### Slide 4 — Data Pipeline, Off-Disk Masking Diagnostic & ROI Provenance
- **Headline:** Masked L1b Space Corners Motivated Our Dual-Band Equatorial Pacific Dark Target
- **On-Slide Key Findings:**
  - **Empirical Plan B Trigger (`ABI-L1b-RadF`):** Off-disk deep-space corners (`Rad[0:50, 0:50]`) are ground-masked (`_FillValue = 4095`, `DQF = -1` $\to$ `NaN`), so L1b does not provide an off-disk detector-noise measurement.
  - **Dual-Band Dark Target:**
    - **`C02` ($0.64\ \mu\text{m}$ VNIR, $0.5\text{ km}$):** Nighttime is classified as `SZA > 90°` at the stored ROI center; 72 C02 scan metrics per complete 24-hour window are included in the nightside statistics. `rad_std` is diagnostic only.
    - **`C13` ($10.3\ \mu\text{m}$ IR, $2.0\text{ km}$):** Uninterrupted 24-hour thermal reference across day/night transitions.
  - **ROI provenance:** Current config is `[-5°, 5°] × [-110°, -100°]`. Event_1 G16/G18 products use the historical `[-5°, 5°] × [-95°, -85°]` ROI; the audit flags this mismatch. Do not claim symmetric views for the stored event_1 comparison.
- **Visual Layout:** Left box: `xarray` diagnostic table (`mask_and_scale=False` vs. `True` showing `4095 / -1` off-disk vs. on-disk samples); right map distinguishes the configured `[-110°, -100°]` ROI from event_1's historical `[-95°, -85°]` ROI. Do not depict the stored event_1 views as symmetric.
- **Speaker Notes *(~2.0 min — Apor-Tamás)*:**
  > Explain that off-disk fill pixels are excluded. The config ROI is not the ROI in the historical event_1 files; show the audit provenance rather than implying identical target geometry. Temporary full-disk files were cleaned after the final G16 ingestion.

---

### Slide 5 — Native-Grid Spike Detection & Synthetic Snow Validation
- **Headline:** Native-Grid $3\times 3$ MAD Filtering Recovers Injected Spikes Without Resampling Blur
- **On-Slide Algorithm & Validation Summary:**
  - **Native Resolution Preserved:** `C02` ($21696^2$) has **$16\times$ more pixels/deg²** than `C13` ($5424^2$); we never regrid prior to detection so $0.5\text{ km}$ hits are never diluted by $4\times 4$ averaging.
  - **Two-Stage Metric (`src/analysis/metrics.py`):**
    1. Track operational `DQF != 0` fractions (`codes 1–4`), then fill flagged pixels with the `DQF == 0` scene median to prevent filter edge-bleed.
    2. Compute $3\times 3$ local-median residual $r = \tilde{R} - \operatorname{Median}_{3\times 3}(\tilde{R})$, robust scale $\hat{\sigma}_{\text{MAD}} = 1.4826\,\operatorname{median}|r - \tilde{r}|$, and normalize $>5\hat{\sigma}_{\text{MAD}}$ positive spikes to **parts per million (`outlier_rate_ppm`)**.
  - **Unit & Synthetic Injection Benchmark (`tests/test_metrics.py`):**
    - Clean `C02` dark baseline ($40{,}000\text{ px}$): $\le 3$ false positives; accurate $\hat{\sigma}_{\text{MAD}}$ recovery.
    - $+8\sigma$ injected spikes: C02 test acceptance is **at least 48/50 (96%)**; the thermal-gradient C13 test accepts **at least 9/10 (90%)**. These are synthetic test thresholds, not observed-satellite hit rates.
- **Visual Layout:** Top: 4-step schematic (`Raw Rad + DQF` $\to$ `DQF 1–4 Audit & Median Fill` $\to$ `3×3 Median Residual` $\to$ `>5σ_MAD PPM Rate`); Bottom: synthetic injection illustration. Use Figure 1 for the generated nominal threshold curve; it is not an empirically measured recovery curve.
- **Speaker Notes *(~2.0 min — Claudiu)*:**
  > Walk through why we validated the detector on synthetic snow *before* interpreting storm scans. The injection tests establish synthetic acceptance thresholds; they do not establish the physical sensitivity to real ABI particle events.

---

## 4. Slides 6–10: Generated-Output Plan

- **Slide 6 (Event 1 Time Series):** Use [Figure 2](../figures/figure_2_event1_timeseries.png). The generated stats row for event_1 G16 C13 / `proton_gt10` is n=144, peak lag +100 min, $r=-0.421947$, p=0.668663. The event_1 G16 C02 row uses 72 nightside pairs and gives +160 min, $r=0.467337$, p=0.690619. Do not infer a significant proton association from either row.
- **Slide 7 (Multi-Event & Control Comparison):** Use [Figure 3](../figures/figure_3_event_comparison.png), which plots G16 C13 group mean outlier rates with 95% block intervals (not event-minus-control differences):

  | Window | Scans | Mean ppm | 95% block CI ppm |
  | :--- | ---: | ---: | :--- |
  | `baseline` | 144 | 78333.311858 | [71834.371134, 84308.486756] |
  | `control_flare` | 144 | 88580.521322 | [83133.501792, 94376.609863] |
  | `event_1` | 144 | 86430.212329 | [82029.359434, 91707.996787] |
  | `event_2` | 144 | 55876.772599 | [51616.730481, 60515.186284] |
  | `event_3` | 142 | 80879.869120 | [77926.813867, 83829.080468] |

- **Slide 8 (Cross-Validation & Lag Inference):** Use [Figure 4](../figures/figure_4_cross_validation_and_lags.png) and the 144 aligned event_1 scan pairs. The smallest nominal p across all 48 tests is 0.041916 for event_1 G18 C02 / `proton_gt10` at +110 min ($r=0.792646$, n=72); the ROI differs from the current config and the p-value does not survive 48-test Bonferroni correction. Figure 4 itself shows the event_1 C13 G16/G18 scatter and G16 C13 peak correlations, not a permutation null distribution.
- **Slide 9 (Detectability & Scope):** State the tested synthetic injection acceptance (at least 48/50 isolated +8σ spikes recovered in C02 and at least 9/10 in the C13 gradient scene). Figure 1's amplitude curve is nominal threshold behavior, not an empirically fitted physical detection curve. Explain the event_1 ROI provenance difference, event_3's missing `05:10Z` and `09:10Z` C13 scans, G18 coverage limited to event_1, and reconstructed proton thresholds.
- **Slide 10 (Conclusions & Reproducibility):** Present a reproducible pipeline, not a causal or operational-resilience conclusion: `fetch_swpc_flux` → `metrics` → `stats` → `make_figures` → `run_batch_audit.py`. Cite the exact exports and caveats in [`paper_draft.md`](paper_draft.md) and [`data/exports/stats_summary.csv`](../data/exports/stats_summary.csv).

The full 48-row lag/correlation/p-value table and all group bootstrap intervals are in [`paper_draft.md`](paper_draft.md) and [`data/exports/stats_summary.csv`](../data/exports/stats_summary.csv); keep slide summaries synchronized to those generated files.
