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
   - *Dual-band dark-target solution:* Pair $0.5\text{ km}$ nightside visible (`C02`, zero solar signal) with 24-hour $2.0\text{ km}$ clean IR (`C13`) over a landmass-free $10^\circ \times 10^\circ$ equatorial Pacific box (`[-5°, 5°] × [-110°, -100°]`) viewed symmetrically by **both** GOES-16 and GOES-18.
   - *Causal controls & synthetic calibration:* Separate penetrating protons from prompt 8-minute flare X-rays using two major 2024 SPEs (`event_1` GLE #74, `event_3` June S3), an `X8.7` SEP-tail window (`event_2`), a strong **non-SPE `X4.5` flare negative control** (`control_flare`), and a quiet `baseline`—validated first by $\ge 96\%$ recovery on injected $+8\sigma$ synthetic snow.
3. **Result (Dual-Outcome Resilient Framing):**
   - Quantify `outlier_rate_ppm` ($>5\hat{\sigma}_{\text{MAD}}$ in `DQF == 0`), `dqf_nonzero_frac`, GOES-16/18 co-temporal pairing ($144$ scan pairs at $\Delta t \approx 1.5\text{ s}$), and autocorrelation-safe lag/permutation *p*-values—reporting either the detected proton-lagged snow excess *or* a calibrated upper bound on unflagged L1b leakage.
4. **So-What (Actionable Takeaway for Satellite & Downstream Users):**
   - Provides empirical radiation-storm reliability benchmarks (and `DQF` sufficiency guidance) for operational L1b/L2 weather retrieval consumers during Solar Cycle 25 maxima.

---

## 2. Visual Style & Slide Deck Skeleton (10 Slides)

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
| **1** | Intro | **Dr. Equator: Quantifying Energetic-Proton "Snow" in Geostationary Weather Imagers** | Split hero graphic: SOHO proton snowstorm vs. GOES-16/18 symmetric Pacific viewing diagram | **Lucian** (`1.5 min`) |
| **2** | Problem | **Penetrating Protons—Not Prompt Flare X-Rays—Threaten Geostationary Focal Planes** | Schematic timeline: 8 min X-ray photons vs. delayed $>10\text{–}100\text{ MeV}$ SEP protons hitting ABI `L1b` | **Lucian** (`2.0 min`) |
| **3** | Design | **A Controlled 2024 Experiment Separates Proton Bombardment from Solar Flare Illumination** | 5-row empirical event matrix (`event_1`–`3`, `control_flare` `X4.5`, `baseline`) with verified GOES-16 fluxes | **Lucian** (`2.0 min`) |
| **4** | Data & ROI | **Masked Off-Disk L1b Space Pixels Motivate Our Symmetric Dual-Band Ocean Dark Target** | Diagnostic callout (`_FillValue=4095, DQF=-1`) + map of `[-5°, 5°] × [-110°, -100°]` between G16 & G18 | **Apor-Tamás** (`2.0 min`) |
| **5** | Detector | **Native-Grid $3\times 3$ MAD Filtering Recovers $\ge 96\%$ of Single-Pixel Spikes Without Resampling Blur** | Pipeline flowchart + synthetic $+8\sigma$ injection before/after residual panel (`test_metrics.py`) | **Claudiu** (`2.0 min`) |
| **6** | Results I | **Event 1 (May 2024 GLE #74): ABI Snow & DQF Dynamics Across the Relativistic Proton Peak** | Figure 2: 4-panel aligned `XRS-B`, `SGPS` protons, `C02`/`C13` `outlier_rate_ppm`, and `DQF != 0` | **Claudiu** (`2.5 min`) |
| **7** | Results II | **SPE Storms vs. Non-SPE `X4.5` Control & Quiet Baseline Across Solar Cycle 25 Peaks** | Figure 3: Multi-window `outlier_rate_ppm` & `DQF` comparison with moving-block bootstrap $95\%$ CIs | **Claudiu** (`2.0 min`) |
| **8** | Cross-Val | **Co-Observing GOES-16/18 Pairs ($1.5\text{ s}$ Cadence Match) & Autocorrelation-Safe Lag Tests** | Figure 4: 144-pair G16 vs. G18 cross-validation + lag cross-correlation vs. circular-shift null band | **Apor-Tamás** (`2.5 min`) |
| **9** | Discussion | **Operational L1b Resilience, Detectability Thresholds & EUMETSAT SEVIRI Archive Scope** | Detectability curve (spike amplitude vs. recall) + operational guidance card for L1b/L2 data users | **Apor-Tamás / Lucian** (`2.0 min`) |
| **10** | Summary | **Conclusions: Verified Pipeline, Key Findings & Takeaways for Space-Weather Operations** | 3 concise takeaway cards + reproducible open-source pipeline summary | **Lucian** (`1.5 min`) |

---

## 3. Drafted Slides 1–5 *(Ready for Checkpoint 2 Workshop — Thu 3 Dec)*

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
| **`event_1`** (`May 10–11`) | **SPE #1 (GLE #74 Relativistic)** | `X5.8` (`01:23Z`) | `79.6 pfu` | **`0.474 pfu`** |
| **`event_3`** (`Jun 08–09`) | **SPE #2 (Peak 2024 Fluence)** | `M9.8` (`01:49Z`) | **`665.1 pfu`** | `0.290 pfu` |
| **`event_2`** (`May 14–15`) | **Cycle-25 Max Flare + SEP Tail** | **`X8.7`** (`16:51Z`) | `46.4 pfu` | `0.326 pfu` |
| **`control_flare`** (`May 05–06`) | **Non-SPE Flare Negative Control** | `X4.5` (`06:35Z`) | **`0.71 pfu`** *(flat)* | `0.273 pfu` |
| **`baseline`** (`May 01–02`) | **Pre-Storm Quiet Control** | `M1.9` (`22:31Z`) | **`0.86 pfu`** *(flat)* | `0.260 pfu` |

- **Bottom Callout — Falsifiable Test:** Genuine proton snow must rise during `event_1`/`event_3` (especially hard-spectrum `event_1`), remain **indistinguishable from `baseline` during `control_flare` (`X4.5` at local Pacific midnight)**, and co-occur on GOES-16 and GOES-18.
- **Speaker Notes *(~2.0 min — Lucian)*:**
  > Walk through why this 5-window matrix is airtight. Every number here comes directly from our GOES-16 L2 ingestion script. Notice `control_flare` on May 6: an intense `X4.5` flare peaking at `06:35 UTC`—right at local midnight over our Pacific ROI—yet $>10\text{ MeV}$ protons stayed completely flat at $0.71\text{ pfu}$. Meanwhile `event_1` gives us Ground Level Enhancement #74 (the hardest $>100\text{ MeV}$ spectrum), and `event_3` gives us $665\text{ pfu}$ ($>800\times$ background), triggered by only an `M9.8` flare.

---

### Slide 4 — Data Pipeline, Off-Disk Masking Diagnostic & Symmetric ROI
- **Headline:** Masked L1b Space Corners Triggered Our Symmetric Dual-Band Equatorial Pacific Dark Target
- **On-Slide Key Findings:**
  - **Empirical Plan B Trigger (`ABI-L1b-RadF`):** Off-disk deep-space corners (`Rad[0:50, 0:50]`) contain **zero sensor noise**—100% are ground-masked (`_FillValue = 4095`, `DQF = -1` $\to$ `NaN`).
  - **Dual-Band Dark Target:**
    - **`C02` ($0.64\ \mu\text{m}$ VNIR, $0.5\text{ km}$):** Zero-centered dark ocean noise floor at night ($\text{median} = 0.010, \sigma = 0.552$, 100% `DQF = 0`); gated by $\sigma_{\text{Rad}} < 2.5$.
    - **`C13` ($10.3\ \mu\text{m}$ IR, $2.0\text{ km}$):** Uninterrupted 24-hour thermal reference across day/night transitions.
  - **Island-Free Symmetric ROI (`[-5°, 5°] × [-110°, -100°]`):** Shifted west to exclude the Galápagos Islands ($>1{,}000\text{ km}$ open ocean), centered at $105^\circ\text{W}$ for **symmetric $\sim 30^\circ$ viewing angles** from GOES-16 ($75.2^\circ\text{W}$) & GOES-18 ($137.2^\circ\text{W}$) and `07:00 UTC` local midnight.
- **Visual Layout:** Left box: `xarray` diagnostic table (`mask_and_scale=False` vs. `True` showing `4095 / -1` off-disk vs. clean `C02` ocean box); Right map: equatorial Pacific map showing excluded Galápagos (`~90°W`), locked `[-110°, -100°]` ROI, and symmetric G16/G18 lines of sight.
- **Speaker Notes *(~2.0 min — Apor-Tamás)*:**
  > Explain our Day-1 diagnostic check on `noaa-goes16` S3: NOAA masks off-disk space pixels in L1b before publication, which immediately ruled out off-disk noise monitoring. We verified a nightside `C02` ocean box with zero cloud reflectance and shifted our $10^\circ \times 10^\circ$ ROI west of the Galápagos so there is zero landmass thermal contrast and nearly identical fixed-grid scan angles from both GOES-16 and GOES-18. Raw full-disk files are cropped on the fly and deleted immediately to keep local storage compact.

---

### Slide 5 — Native-Grid Spike Detection & Synthetic Snow Validation
- **Headline:** Native-Grid $3\times 3$ MAD Filtering Recovers $\ge 96\%$ of Single-Pixel Spikes Without Resampling Blur
- **On-Slide Algorithm & Validation Summary:**
  - **Native Resolution Preserved:** `C02` ($21696^2$) has **$16\times$ more pixels/deg²** than `C13` ($5424^2$); we never regrid prior to detection so $0.5\text{ km}$ hits are never diluted by $4\times 4$ averaging.
  - **Two-Stage Metric (`src/analysis/metrics.py`):**
    1. Track operational `DQF != 0` fractions (`codes 1–4`), then fill flagged pixels with the `DQF == 0` scene median to prevent filter edge-bleed.
    2. Compute $3\times 3$ local-median residual $r = \tilde{R} - \operatorname{Median}_{3\times 3}(\tilde{R})$, robust scale $\hat{\sigma}_{\text{MAD}} = 1.4826\,\operatorname{median}|r - \tilde{r}|$, and normalize $>5\hat{\sigma}_{\text{MAD}}$ positive spikes to **parts per million (`outlier_rate_ppm`)**.
  - **Unit & Synthetic Injection Benchmark (`tests/test_metrics.py`):**
    - Clean `C02` dark baseline ($40{,}000\text{ px}$): $\le 3$ false positives; accurate $\hat{\sigma}_{\text{MAD}}$ recovery.
    - $+8\sigma$ injected proton spikes: **$\ge 96\%$ recovery** ($48\text{–}50/50$ spikes) on both dark `C02` and thermal-gradient `C13` scenes; **zero bleed** adjacent to `DQF = 9999` corrupted rows.
- **Visual Layout:** Top: 4-step schematic (`Raw Rad + DQF` $\to$ `DQF 1–4 Audit & Median Fill` $\to$ `3×3 Median Residual` $\to$ `>5σ_MAD PPM Rate`); Bottom: side-by-side synthetic $200\times 200$ `C02` patch + $3\times 3$ residual histogram showing clean separation of $+8\sigma$ injected spikes above the $5\hat{\sigma}_{\text{MAD}}$ cutoff.
- **Speaker Notes *(~2.0 min — Claudiu)*:**
  > Walk through why we validated the detector on synthetic snow *before* touching storm scans. By separating `DQF != 0` tracking from `DQF == 0` residual filtering—and normalizing counts to parts per million—we can directly compare $0.5\text{ km}$ `C02` against $2.0\text{ km}$ `C13` and guarantee that even if real L1b data shows a subtle or null unflagged signal, we know our exact sensitivity floor.

---

## 4. Slides 6–10 Placeholders *(Populate Fri 4 – Sun 6 Dec)*

- **Slide 6 (Event 1 Time Series):** Insert restyled 4-panel `checkpoint1_event1_timeseries.png` (GOES-16 + GOES-18 overlay) and highlight behavior across `06:19 UTC` (`>100 MeV` GLE #74 peak) and `09:13 UTC` (`>10 MeV` peak).
- **Slide 7 (Multi-Event & Control Comparison):** Insert Figure 3 comparing `baseline`, `control_flare` (`X4.5`), `event_1`, `event_2`, and `event_3` with moving-block bootstrap $95\%$ CIs.
- **Slide 8 (Cross-Validation & Lag Inference):** Insert Figure 4 pairing the 144 aligned GOES-16/18 scans (`event_1_g16_g18_alignment.csv`) + `stats.py` lag cross-correlation and circular-shift permutation null distribution.
- **Slide 9 (Detectability & Scope):** Summarize synthetic minimum detectable snow curve, operational `DQF` sufficiency, and EUMETSAT `HRSEVIRI` diagnostic status (`Trigger C`).
- **Slide 10 (Conclusions & Reproducibility):** Three crisp takeaways + reproducible CLI workflow (`goes_downloader` $\to$ `fetch_swpc_flux` $\to$ `align_goes_crossval` $\to$ `metrics` & `stats` $\to$ `make_figures`).
