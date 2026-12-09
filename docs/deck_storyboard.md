# Dr. Equator — Presentation Storyboard & Speaker Guide (10 Slides)

> **Deliverable Deck File:** [`docs/slides_v1.html`](slides_v1.html) *(16:9 interactive deck — keyboard arrows, `N` for speaker notes, print-to-PDF ready, live **Interactive Explorer ↗** button)*
> **Interactive Q&A Dashboard:** [`docs/dosimeter_explorer.html`](dosimeter_explorer.html) *(offline-ready zero-CDN explorer with Figures 1–7, spacecraft-matched GOES-16/18 SGPS fluxes, deep-night `SZA ≥ 105°` contrasts & gap-aware UTC lag curves)*
> **Target Pitch Duration:** 14–15 minutes (3 speakers) + judge Q&A ([`docs/qa_prep.md`](qa_prep.md))
> **Primary References:** [Manuscript & Tables](paper_draft.md) · [Methods](methods.md) · [Statistical Export](../data/exports/stats_summary.csv)
> **Visual Standard:** Assertion–Evidence slide layout synced to [`src/visualization/plot_style.mplstyle`](../src/visualization/plot_style.mplstyle) (Okabe–Ito colorblind-safe palette).

---

## 1. Narrative Arc (*Problem → Method → Result → So-What*)

1. **Problem (Operational Blind Spot at $L \approx 6.6$):** Intense Solar Proton Events (SPEs) fill raw coronagraphs with "detector snow," yet operational geostationary imagers (GOES-16/18 ABI) run continuously in the same radiation belt feeding automated cloud-mask, SST, and NWP pipelines. How often do unusually bright local outliers appear in calibrated Level-1b (`DQF == 0`) imagery during 2024 solar storms?
2. **Method (Physics-First Dark-Target Experiment):** NOAA masks off-disk space pixels (`_FillValue = 4095`, `DQF = -1`), so we analyze an island-free $10^\circ \times 10^\circ$ equatorial Pacific ROI (`[-5°, 5°] × [-110°, -100°]`) across five 24-hour 2024 windows for both GOES-16 and GOES-18 (2,878 scans). We apply a native-grid `DQF == 0` $3 \times 3$ local-median $>5\hat{\sigma}_{\text{MAD}}$ spike + connected-component detector, gated by `SZA > 90°` for visible `C02`.
3. **Result (Empirical Sensitivity, Descriptive Rates & Spatial Overlap Caveat):** Empirical baseline-scene injection confirms recovery curves across $+2\sigma$ to $+15\sigma$ (`figure_1`). We inspect real deep-night `C02` scans (`figure_5`), compare all 5 windows with moving-block bootstrap 95% CIs (`figure_3`), and audit dual-satellite alignment and lag correlations across 80 tests (`figure_4`). All 718 paired scans share full `0.05°` ROI support (`1.000`), with high temporal rate correlations (`0.873–0.999`) *and* substantial geographic outlier-mask overlap (mean Jaccard `0.427–0.550`, coincident-cell fraction `0.621–0.960`); zero-lag circular-shift tests yield no FDR-significant associations (`min p = 0.0359`, `min q = 0.5456`). These results describe image structure and do not prove particle causation or focal-plane independence.
4. **So-What (Proposed "Secondary Dosimeter" & Pre-Filter Concept):** Once calibrated against independent particle-strike labels and gap-aware lag permutations, this lightweight real-time filter outlines a zero-hardware focal-plane transient monitor and Level-1b/Level-2 quality pre-filter concept for NOAA/NESDIS and EUMETSAT.

---

## 2. 10-Slide Blueprint & Speaker Split

| Slide | Title / Assertion | Mapped Figure(s) | Speaker | Time |
| :---: | :--- | :--- | :---: | :---: |
| **1** | **Dr. Equator: Measuring Bright-Pixel Outliers ("Snow") in GOES-16/18 ABI Imagery** | [`figure_5_detector_snow_stamp.png`](../figures/figure_5_detector_snow_stamp.png) (preview) | **Lucian** | `1.5 min` |
| **2** | **Operational Problem & Physics Motivation: Stopping-Power Threshold vs. X-Ray Flares** | Shielding stopping-power framing ($2\text{–}4\text{ mm}$ Al-eq, $\gtrsim 30\text{–}50\text{ MeV}$) | **Lucian** | `1.5 min` |
| **3** | **Open-Ocean Dark-Target Methodology: DQF Partitioning, $3\times 3$ MAD Spikes & Morphology** | 4-stage pipeline diagram (`SZA > 90°` nightside gate + `>5σ_MAD`) | **Claudiu** | `1.5 min` |
| **4** | **Five-Window Dual-Satellite Dataset & Trigger C Geographic-Coverage Audit** | 5-window Table 1 summary + locked `[-5°, 5°] × [-110°, -100°]` geometry | **Apor** | `1.5 min` |
| **5** | **Empirical Detection Sensitivity on Baseline GOES-16 Imagery** | [`figure_1_method_and_injection.png`](../figures/figure_1_method_and_injection.png) | **Claudiu** | `1.5 min` |
| **6** | **Event 1 Time-Series Context & Real Deep-Night `C02` Visual Stamp** | [`figure_2_event1_timeseries.png`](../figures/figure_2_event1_timeseries.png) + [`figure_5_detector_snow_stamp.png`](../figures/figure_5_detector_snow_stamp.png) | **Lucian** | `2.0 min` |
| **7** | **Multi-Window Comparison Across Storms, `X4.5` Control & Quiet Baseline (Block-Bootstrap 95% CIs)** | [`figure_3_event_comparison.png`](../figures/figure_3_event_comparison.png) | **Claudiu** | `2.0 min` |
| **8** | **Dual-Satellite Alignment, Shared ROI Overlap & 80-Test Lag/FDR Audit** | [`figure_4_cross_validation_and_lags.png`](../figures/figure_4_cross_validation_and_lags.png) | **Apor** | `2.0 min` |
| **9** | **Limitations, Observational Controls & Provenance Guardrails** | Controls & caveats checklist (spatial overlap, gaps, P11 `>500 MeV`, EUMETSAT 403) | **Lucian** | `1.0 min` |
| **10** | **Operational Concept ("Secondary Dosimeter" & L1b Pre-Filter) & Next Steps** | Dual-value operational concept + reproducible CLI & 43+ tests | **Lucian** | `1.0 min` |

*Speaker Totals:* **Lucian:** `7.0 min` (Slides 1, 2, 6, 9, 10) · **Claudiu:** `5.0 min` (Slides 3, 5, 7) · **Apor-Tamás:** `3.5 min` (Slides 4, 8). Total: **15.5 min** (trim handoffs lightly to land at **14–15 min**).

---

## 3. Slide-by-Slide Content & Speaker Notes (Slides 1–10)

### Slide 1 — Title + Visual Hook *(Lucian — 1.5 min)*
- **Headline:** Measuring Bright-Pixel Outliers ("Snow") in GOES-16/18 ABI Level-1b Imagery
- **On-Slide Points:**
  - Team **Dr. Equator** (ROSPIN): Lucian Popescu · Claudiu Grigore · Apor-Tamás Szakács
  - Preview of native $0.5\text{ km}$ GOES-16 nightside `C02` visual stamp ([`figure_5_detector_snow_stamp.png`](../figures/figure_5_detector_snow_stamp.png)) contrasting a quiet baseline midnight scan (`0` candidates) with a compact 2-pixel `+31.3σ_MAD` candidate cluster during the May 11, 2024 storm (`06:05 UTC`, `SZA = 158.2°`).
  - Core question: how often do unusually bright local outliers persist in operational `DQF == 0` ABI radiances during 2024 solar storms, and what can (and cannot) distinguish particle hits from shared scene texture?
- **Speaker Notes:** Open directly on the visual contrast in Figure 5. Emphasize the central scientific discipline of our talk: counting unusual pixels is straightforward, whereas attributing their physical cause requires careful controls and honest reporting of null or ambiguous evidence.

---

### Slide 2 — Operational Problem & Physics Motivation *(Lucian — 1.5 min)*
- **Headline:** Stopping-Power Physics Motivates Testing Energetic Protons Against a Non-SPE X-Ray Flare
- **On-Slide Points:**
  - **Shielding cutoff hypothesis:** ABI optics, baffles, and cryostat walls present $\sim 2\text{–}4\text{ mm}$ Al-equivalent shielding ($\approx 0.5\text{–}1.1\ \text{g cm}^{-2}$), requiring $\gtrsim 30\text{–}50\text{ MeV}$ proton kinetic energy to penetrate to the Si (`C02`) and HgCdTe (`C13`) focal planes.
  - **X-ray flares stop at the aperture:** Soft X-rays (`XRS-B`, $0.1\text{–}0.8\ \text{nm}$, $1.5\text{–}12\text{ keV}$) have micrometer attenuation lengths and cannot directly produce focal-plane snow.
  - **Experimental design:** Comparing three SPE storm windows against a strong non-SPE `X4.5` flare control (`control_flare`) and a quiet reference (`baseline`) tests whether candidate rates track proton enhancements rather than flare photon brightness.
- **Speaker Notes:** Explain why picking storm days by X-ray class alone is a classic trap. The stopping-power cutoff motivates both our multi-threshold `SGPS` proton reconstructions (`>10`, `>50`, `>100 MeV`) and our May 5–6 `X4.5` non-SPE control window.

---

### Slide 3 — Open-Ocean Dark-Target Methodology *(Claudiu — 1.5 min)*
- **Headline:** Native-Grid `DQF` Partitioning, $3\times 3$ MAD Filtering, `SZA > 90°` Gating & Morphology
- **On-Slide Points:**
  - **Off-disk masking guardrail:** NOAA ground processing fills off-disk deep-space corners with `_FillValue = 4095` and `DQF = -1` (`NaN`), so we evaluate on-disk open-ocean targets (`C02` $0.5\text{ km}$ nightside VNIR + `C13` $2.0\text{ km}$ 24 h IR) at native resolution ($16\times$ pixel ratio, zero resampling blur).
  - **Exact detector ([`src/analysis/metrics.py`](../src/analysis/metrics.py)):** Track `DQF 1–4` fractions separately on jointly valid pixels; replace non-`DQF == 0` pixels with the `DQF == 0` scene median; compute $3\times 3$ median residual $r = \tilde{R} - \operatorname{Median}_{3\times 3}(\tilde{R})$; flag positive spikes $>5\hat{\sigma}_{\text{MAD}}$ normalized to `outlier_rate_ppm`.
  - **Nightside & morphology controls:** Gate `C02` by scan-time ROI-center solar zenith angle (`SZA > 90°`) and partition 8-connected components into `single_pixel_count` vs. `multi_pixel_streak_count`.
- **Speaker Notes:** Walk cleanly through the four stages. Highlight why native resolution matters: averaging $0.5\text{ km}$ `C02` to $2.0\text{ km}$ `C13` blends $4\times 4 = 16$ pixels, diluting a single-pixel transient by $16\times$.

---

### Slide 4 — Five-Window Dual-Satellite Dataset & Coverage Audit *(Apor-Tamás — 1.5 min)*
- **Headline:** Five 2024 Windows & Projection-Corrected GOES-16/18 Coverage Replace Restricted EUMETSAT Access
- **On-Slide Points:**
  - **Five 24 h UTC windows (2,878 processed scans):** Three Solar Cycle 25 SPEs (`event_1` X5.8 / `324.0 pfu`, `event_2` X8.7 / `101.2 pfu`, `event_3` M9.8 / `942.4 pfu`), one non-SPE `X4.5` flare control (`0.78 pfu`), and one quiet baseline (`0.89 pfu`). Every satellite/band has 144/144 scans except `event_3` G16 `C13` (142/144; `05:10Z` and `09:10Z` absent from NOAA).
  - **Trigger C pivot:** EUMETSAT `HRSEVIRI` returned HTTP 403 on license restrictions; pivoting to anonymous NOAA S3 `noaa-goes16` ($75.2^\circ\text{W}$) + `noaa-goes18` ($137.0^\circ\text{W}$) yields 718 paired scans (`Δt ≤ 1.7 s` in `event_1`, `≤ 3.8 s` across all windows).
  - **Locked open-ocean ROI (`[-5°, 5°] × [-110°, -100°]`):** $>1{,}000\text{ km}$ west of Galápagos, symmetric $\theta_v \approx 34^\circ$ ($\sec\theta_v \approx 1.21$), local solar midnight at `07:00 UTC`, and `1.000` shared `0.05°` ROI support across all matched pairs after projection-corrected re-ingestion.
- **Speaker Notes:** Explain the deterministic S3 ingestion, zero leftover temporary files (`data/raw_tmp/` = 0 `.nc`), and how projection-corrected cropping resolved the historical ROI mismatch so all five windows share identical geographic bounds.

---

### Slide 5 — Empirical Detection Sensitivity on Baseline Imagery *(Claudiu — 1.5 min)*
- **Headline:** Baseline-Scene Injection Curves Quantify Detection Efficiency Across $+2\sigma$ to $+15\sigma$
- **Visual:** [`figures/figure_1_method_and_injection.png`](../figures/figure_1_method_and_injection.png)
- **On-Slide Points:**
  - **Empirical experiment ([`empirical_spike_recovery.csv`](../data/exports/empirical_spike_recovery.csv)):** Deterministic random 1-pixel and $2\times 2$ positive injections into real baseline G16 scans (72 nightside `C02` scans, 1,728 trials/point; 144 `C13` scans, 3,456 trials/point) with 95% Wilson intervals.
  - **Recovery milestones:** At $+5\sigma$, 1-px / $2\times 2$ recovery is `42.19% / 0.12%` (`C02`) and `30.61% / 0.90%` (`C13`). At $+8\sigma$, recovery reaches `100% / 100%` (`C02`) and `94.99% / 87.30%` (`C13`).
  - **Baseline candidate floor:** Mean baseline rates are `220.50 ppm` (`C02`, driven mostly by twilight `90° < SZA < 105°`) and `60,474.32 ppm` (`C13`, cloud/surface texture)—scene-dependent candidates, not verified false positives or in-flight particle recall.
- **Speaker Notes:** Distinguish the seeded unit tests (`test_metrics.py`, which check total counts) from Figure 1's empirical location-matched baseline recovery curves. Emphasize that these curves calibrate detector sensitivity to injected amplitudes rather than measuring real in-flight particle-hit recall.

---

### Slide 6 — Event 1 Time-Series Context & Real Deep-Night `C02` Stamp *(Lucian — 2.0 min)*
- **Headline:** Pairing Event 1 Space-Weather Time Series with Native $0.5\text{ km}$ Deep-Night `C02` Imagery
- **Visuals:** Left: [`figures/figure_2_event1_timeseries.png`](../figures/figure_2_event1_timeseries.png) · Right: [`figures/figure_5_detector_snow_stamp.png`](../figures/figure_5_detector_snow_stamp.png)
- **On-Slide Points:**
  - **Macro context (Figure 2):** On May 11, the `X5.8` X-ray peak (`01:23 UTC`) preceded the reconstructed `>100 MeV` proton peak (`07:06 UTC`, `6.65 pfu`). The `C02` trace covers local night only (`SZA > 90°`), dropping near zero across deep night (`SZA ≥ 105°`) with elevated edges near twilight.
  - **Pixel-level visual stamp (Figure 5):** Contrasts quiet baseline (`2024-05-02 07:05 UTC`, `SZA = 164.6°`, `0` hits / `0.000 ppm`, `>10 MeV = 0.376 pfu`) against May 11 storm deep night (`2024-05-11 06:05 UTC`, `SZA = 158.2°`, one 2-pixel `>5σ_MAD` cluster peaking at `+31.3σ_MAD` / `0.515 ppm`, `>10/>50/>100 MeV = 44.44 / 9.98 / 4.39 pfu`).
  - **Disciplined takeaway:** Visual stamps show how the filter isolates compact bright candidates on dark ocean scenes, but morphology alone cannot prove particle causation without independent strike labels.
- **Speaker Notes:** Guide the audience from the 24-hour multi-panel timeline on the left to the zoomed `100×100 px` native $0.5\text{ km}$ stamp on the right. Note explicitly that deep-night G16 `C02` records very few isolated spikes (`0` in `control_flare`, `2` in `baseline`, `9` in `event_1`, `10` in `event_3` across 59 deep-night scans each), while the overall `SZA > 90°` window mean is dominated by twilight boundary frames.

---

### Slide 7 — Multi-Window Comparison Across Storms, `X4.5` Control & Quiet Baseline *(Claudiu — 2.0 min)*
- **Headline:** Event 3 Shows the Highest `C13` Mean, While Event 2 Is Lowest—Demonstrating Strong Scene Variance
- **Visual:** [`figures/figure_3_event_comparison.png`](../figures/figure_3_event_comparison.png)
- **On-Slide Points:**
  - **Autocorrelation-safe intervals:** 500 circular moving-block bootstrap resamples (`block_size = 6` scans = `60 min`, seed `42`) quantify uncertainty for each window mean without assuming i.i.d. scans.
  - **Final 5-window `C13` means (G16 / G18):** `event_3` is highest (`81,984 / 83,640 ppm`), followed by `event_1` (`69,580 / 69,777 ppm`), `control_flare` (`66,237 / 66,618 ppm`), `baseline` (`60,474 / 58,714 ppm`), and `event_2` lowest (`43,657 / 43,503 ppm`).
  - **Nightside `C02` means (`SZA > 90°`, 72 scans/window):** `119–220 ppm` (G16) and `252–443 ppm` (G18), orders of magnitude below thermal `C13`. These descriptive group means are not formal event-minus-control hypothesis tests.
- **Speaker Notes:** Point out why `event_2` (`X8.7`, `101 pfu`) sits *below* quiet `baseline` and `control_flare` in `C13`: 24-hour daily means blend cloud regimes with any transient radiation effect, so ordering daily means alone cannot prove or exclude a short-lived particle response.

---

### Slide 8 — Dual-Satellite Alignment, Shared ROI Overlap & 80-Test Lag/FDR Audit *(Apor-Tamás — 2.0 min)*
- **Headline:** Correlated Rates, High Geographic Mask Overlap & Zero FDR-Significant Lag Associations
- **Visual:** [`figures/figure_4_cross_validation_and_lags.png`](../figures/figure_4_cross_validation_and_lags.png)
- **On-Slide Points:**
  - **Temporal alignment (718 paired scan times):** G16 and G18 scan rates correlate tightly (`r = 0.873–0.999` across all 10 event–band groups; `r = 0.999` for `event_1` `C13`).
  - **Geographic overlap audit ([`g16_g18_spatial_independence.csv`](../data/exports/g16_g18_spatial_independence.csv)):** All matched pairs have `1.000` shared `0.05°` ROI support, *and* outlier masks overlap substantially (mean spatial Jaccard `0.427–0.550`; coincident-cell fraction `0.621–0.960`). This does **not** establish independent focal-plane hits—shared cloud/surface structure remains a primary contributor.
  - **80-test lag & circular-shift audit ([`stats_summary.csv`](../data/exports/stats_summary.csv)):** Lag search covers `±180 min`, with `26/80` selected peaks hitting a boundary. Across all 80 zero-lag circular-shift tests (500 shifts, seed `42`), the smallest nominal `p = 0.0359` (above Bonferroni `0.000625`) and smallest Benjamini–Hochberg `fdr_q = 0.5456` (none `< 0.05`).
- **Speaker Notes:** Highlight the scientific value of running the spatial-overlap audit honestly: instead of assuming dual-satellite correlation means independent cosmic-ray hits, reprojecting both outlier masks onto a shared `0.05°` grid revealed 43–55% Jaccard overlap—proving that shared clouds and scene texture dominate the co-variation.

---

### Slide 9 — Limitations, Observational Controls & Provenance Guardrails *(Lucian — 1.0 min)*
- **Headline:** Explicit Guardrails Bound Geometry, Time Gaps, Multiplicity & SWPC Channel Provenance
- **On-Slide Points:**
  - **Spatial & viewing caveats:** Shared ROI bounds (`1.000` support overlap) do not imply identical pixel footprints or independent hits; G16 and G18 observe shared cloud tops from distinct fixed-grid projections.
  - **Time-gap & permutation caveats:** Row-index lags (`10 min/row`) cross the `730 min` daylight break in `event_2` `C02` and two `20 min` NOAA archive gaps in `event_3` G16 `C13` (`05:10Z`, `09:10Z`). Exported `p`-values and `fdr_q` adjust zero-lag tests only, not the selected lag peaks.
  - **Archive & flux provenance:** EUMETSAT `HRSEVIRI` returned HTTP 403 (Trigger C documented). NOAA's cached `AvgIntProtonFlux` is the P11 `>500 MeV` channel, not an official `≥10 MeV` integral (`r = -0.0377` vs. reconstructed `proton_gt10`; `≥100%` inequality is an expected range check, not like-for-like validation).
- **Speaker Notes:** Preempt every tough reviewer question in 60 seconds: state the time-gap, lag-selection, spatial-overlap, and SGPS reconstruction caveats openly before moving to next steps.

---

### Slide 10 — Operational Concept & Next Steps *(Lucian — 1.0 min)*
- **Headline:** Reproducible Open Pipeline & Roadmap Toward Validated Focal-Plane Radiation Monitoring
- **On-Slide Points:**
  - **Proposed operational concept 1 — "Secondary Dosimeter":** Once calibrated with labeled particle hits, fast deep-night `C02` (`SZA ≥ 105°`) spike + streak telemetry could monitor focal-plane transients inside the ABI/MTG-FCI cryostat with zero added spacecraft mass, power, or downlink cost.
  - **Proposed operational concept 2 — L1b/L2 Quality Pre-Filter:** Flagging transient outliers upstream of cloud masks, nighttime SST inversions, and NWP radiance assimilation during severe radiation storms.
  - **Immediate scientific next steps & reproducibility:** Independent strike-label validation and applying opt-in `C02` de-striping (`--destripe-c02`, [`figure_6_destripe_diagnostic.png`](../figures/figure_6_destripe_diagnostic.png)) across the full 2,878-scan archive—building on our gap-aware deep-night contrast suite ([`figure_7_deep_night_and_contrasts.png`](../figures/figure_7_deep_night_and_contrasts.png)), interactive explorer ([`docs/dosimeter_explorer.html`](dosimeter_explorer.html)), GitHub Actions CI, and **55 automated tests** + `scripts/verify_publication.py`.
- **Speaker Notes:** Close by returning to our opening question: we now have an audited, reproducible 2,878-scan pipeline that honestly separates what calibrated Level-1b data can measure today from the labeled validation needed before operational deployment. Invite judge questions.

---

## 4. Quick Rehearsal Q&A Checks

- **Does a high outlier rate mean ABI missed thousands of proton hits?** No—the metric counts positive local residuals among `DQF == 0` pixels. Cloud edges, scene texture, twilight gradients, and changes in $\hat{\sigma}_{\text{MAD}}$ all contribute; independent strike labels are required to measure missed hits.
- **Which window had the highest infrared mean?** `event_3` (`81,984 ppm` G16 / `83,640 ppm` G18), while `control_flare` (`66,237 / 66,618 ppm`) still exceeded quiet `baseline` (`60,474 / 58,714 ppm`) and `event_2` (`43,657 / 43,503 ppm`), underscoring that daily `C13` means reflect scene texture rather than a simple monotonic proton response.
- **What does the smallest `p`-value (`0.035928`) mean?** It is the smallest nominal zero-lag circular-shift `p`-value across 80 tests (`event_3` G16/G18 `C13` vs. `xrsb_flux`). It exceeds the Bonferroni threshold (`0.05 / 80 = 0.000625`), and its Benjamini–Hochberg `fdr_q_value` is `0.545576`; it also does not test the selected lagged peak.
- **Do GOES-16 and GOES-18 cover the same region, and are their spikes independent?** Yes, projection-corrected crops share `1.000` of the `0.05°` ROI grid across all 718 paired scans—but their outlier masks overlap substantially (mean Jaccard `0.427–0.550`, coincident-cell fraction `0.621–0.960`), so common coverage does *not* prove independent focal-plane strikes.
- **Can another team reproduce the paper and figures?** Yes—follow [`README.md`](../README.md): run `python -m scripts.verify_publication` (offline or with `--flux`) and `python -m src.visualization.make_figures` (which uses the tracked `empirical_spike_recovery.csv` when `data/processed/` NetCDFs are absent).
