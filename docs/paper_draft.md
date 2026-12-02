# Quantifying Energetic-Proton "Snow" Anomalies and Operational Flagging Limits in Geostationary Meteorological Imagers During the 2024 Solar Cycle 25 Storms

> **Manuscript Working Draft & Skeleton (`Paper Draft v0.9`)**  
> **Authors:** Lucian Popescu, Claudiu Grigore, Apor-Tamás Szakács *(ROSPIN — Dr. Equator)*  
> **Companion Methodology Specification:** [`docs/methods.md`](methods.md)

---

## Abstract *(Structured Placeholder — Complete After Code Freeze on Mon 7 Dec)*

- **Context:** Intense Solar Proton Events (SPEs) inject relativistic and high-energy protons ($>10\text{–}100\text{ MeV}$) into geostationary orbit ($L \approx 6.6$), depositing transient ionization charge ("detector snow" / single-event upsets, SEUs) in spaceborne optical and infrared focal-plane arrays.
- **Gap:** While raw coronagraph imagery (e.g., SOHO/LASCO) displays dramatic proton snowstorms, the extent to which unflagged single-pixel transients survive on-board/ground Level-1b radiometric calibration and Data Quality Flagging (`DQF`) in operational Earth-observing imagers (GOES-16/18 ABI) remains poorly quantified.
- **Methods:** Using a landmass-free $10^\circ \times 10^\circ$ equatorial Pacific dark-target region (`[-5°, 5°] × [-110°, -100°]`) viewed symmetrically by GOES-16 ($75.2^\circ\text{W}$) and GOES-18 ($137.2^\circ\text{W}$), we combine nightside $0.5\text{ km}$ visible (`C02`, $0.64\ \mu\text{m}$) and 24-hour $2.0\text{ km}$ clean infrared (`C13`, $10.3\ \mu\text{m}$) native-grid scans across major May–June 2024 SPEs (`event_1`–`event_3`), a non-SPE `X4.5` negative-control flare (`control_flare`), and a pre-storm quiet baseline (`baseline`). Synthetic spike injection validates $>5\hat{\sigma}_{\text{MAD}}$ $3 \times 3$ local-median residual recovery ($\ge 96\%$ at $+8\sigma$), while lag cross-correlation, moving-block bootstrap, and circular time-shift permutation tests control for serial autocorrelation.
- **Results *(to lock Mon 7 Dec)*:** `[LOCKED METRICS: Event vs. baseline outlier_rate_ppm Δ, DQF != 0 fraction, GOES-16/18 co-temporal correlation r, optimal proton lag Δt, circular-shift p-value, and minimum detectable SEU threshold.]`
- **Conclusion *(to lock Mon 7 Dec)*:** `[SUMMARY OF OPERATIONAL RESILIENCE / DETECTABILITY THRESHOLD FOR DOWNSTREAM L2 CLOUD & SST RETRIEVALS.]`

---

## 1. Introduction & Physical Background *(Outline)*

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

To decouple energetic proton bombardment from prompt X-ray flare irradiance, we analyze five **24-hour UTC windows** (144 full-disk 10-minute cadences each) anchored on the May–June 2024 peak of Solar Cycle 25 (active region NOAA AR3664 and its solar-rotation return AR3697, alongside AR3663). All flare classes and integral proton peaks below are empirically measured from NOAA NCEI GOES-16 Level-2 1-minute science archives (`sci_xrsf-l2-avg1m` gated on `xrsb_flag == 0`, and telescope-averaged `sci_sgps-l2-avg1m` processed via `src/ingestion/fetch_swpc_flux.py`):

| Window ID | Role in Experimental Design | 24 h UTC Window (`start` $\to$ `end`) | Primary Active Region & Flare Class (Peak UTC) | Peak `XRS-B` ($0.1\text{–}0.8\ \text{nm}$, $\text{W m}^{-2}$) | Peak `>10 MeV` ($\text{pfu}$) | Peak `>50 MeV` ($\text{pfu}$) | Peak `>100 MeV` ($\text{pfu}$, Peak UTC) |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| **`event_1`** | **SPE #1 (Hard-Spectrum Relativistic GLE #74)** | `2024-05-10T18:00Z` $\to$ `2024-05-11T18:00Z` | AR3664 **`X5.8`** (`05-11 01:23Z`) | $5.82 \times 10^{-4}$ | `79.56` (`05-11 09:13Z`) | `6.83` | **`0.474`** (`05-11 06:19Z`) |
| **`event_2`** | **Extreme Western-Limb Flare + Decaying SEP Tail** | `2024-05-14T12:00Z` $\to$ `2024-05-15T12:00Z` | AR3664 **`X8.7`** (`05-14 16:51Z`) | **$8.69 \times 10^{-4}$** | `46.35` (`05-14 12:01Z`) | `0.37` | `0.326` (`05-14 17:14Z`) |
| **`event_3`** | **SPE #2 (Highest-Fluence 2024 Proton Storm)** | `2024-06-08T00:00Z` $\to$ `2024-06-09T00:00Z` | AR3697 **`M9.8`** (`06-08 01:49Z`) | $9.75 \times 10^{-5}$ | **`665.07`** (`06-08 09:17Z`) | **`19.69`** | `0.290` (`06-08 02:54Z`) |
| **`control_flare`** | **Non-SPE Strong Flare (Negative Control)** | `2024-05-05T18:00Z` $\to$ `2024-05-06T18:00Z` | AR3663 **`X4.5`** (`05-06 06:35Z`) | $4.46 \times 10^{-4}$ | **`0.71`** *(GCR floor)* | `0.33` | `0.273` (`05-05 20:38Z`) |
| **`baseline`** | **Pre-Storm Solar-Quiet Control** | `2024-05-01T18:00Z` $\to$ `2024-05-02T18:00Z` | Quiet disk / minor **`M1.9`** (`05-01 22:31Z`) | $1.87 \times 10^{-5}$ | **`0.86`** *(GCR floor)* | `0.31` | `0.260` (`05-02 05:31Z`) |

*Note on proton units:* Tabulated proton peaks reflect the exact 1-minute GOES-16 `SGPS` L2 dual-telescope (`+X`/`-X`) mean reconstructed in `fetch_swpc_flux.py` (operational 5-minute smoothed SWPC primary-channel alerts peak slightly higher, reaching NOAA S2–S3 thresholds during `event_1` and `event_3`). Crucially, `event_1` maximizes penetrating $>100\text{ MeV}$ relativistic protons (GLE #74), `event_3` maximizes $>10\text{ MeV}$ and $>50\text{ MeV}$ storm fluence ($800\times$ quiet background), and `control_flare` delivers an `X4.5` flare at `06:35 UTC` (local Pacific midnight) with **zero proton elevation** ($0.71\text{ pfu}$ vs. $0.86\text{ pfu}$ on `baseline`).

---

## 3. Data & Methodology *(Summary — Full Specification in [`docs/methods.md`](methods.md))*

1. **Off-Disk Space Masking Diagnostic (Plan B Guardrail):** Empirical inspection of `ABI-L1b-RadF` (`2024/131/03/`) showed that off-disk deep-space corners (`Rad[0:50, 0:50]`) contain strictly raw `_FillValue = 4095` and `DQF = -1` (`NaN` when decoded), motivating our on-disk **dual-band dark-target design** (`C02` $0.64\ \mu\text{m}$ nightside dark ocean gated by $\sigma_{\text{Rad}} < 2.5$, paired with 24 h `C13` $10.3\ \mu\text{m}$ clean IR ocean).
2. **Symmetric Island-Free ROI (`[-5°, 5°] × [-110°, -100°]`):** Positioned $>1{,}000\text{ km}$ from land (west of the Galápagos Islands), providing local solar midnight at `07:00 UTC` and symmetric fixed-grid viewing angles ($|x| \in [0.073, 0.104]\text{ rad}$) from GOES-16 and GOES-18.
3. **Native-Grid Metrics (`src/analysis/metrics.py`):** Preserves native $(y, x)$ resolution ($0.5\text{ km}$ `C02` vs. $2.0\text{ km}$ `C13`, $16\times$ pixel-count ratio), tracks `DQF 1–4` fractions separately, median-fills non-`DQF == 0` pixels, applies a $3 \times 3$ median high-pass filter, and reports $>5\hat{\sigma}_{\text{MAD}}$ positive spike rates in **parts per million (`outlier_rate_ppm`)**.
4. **Cross-Platform Pairing & EUMETSAT Check (`src/ingestion/align_goes_crossval.py`, `eumetsat_client.py`):** Pairs 144 GOES-16 and GOES-18 scan sets within $1.4\text{–}1.6\text{ s}$ across `event_1`, complemented by an HRSEVIRI (`IR_108`, `VIS006`) archive diagnostic on MSG.
5. **Autocorrelation-Safe Inference (`src/analysis/stats.py`):** Evaluates predictor–response lags via cross-correlation, confidence intervals via moving-block bootstrap (Künsch, 1989), and empirical *p*-values via circular time-shift permutation.

---

## 4. Results Section Skeleton & Planned Figure / Table Inventory

### 4.1 Detector Validation & Synthetic Snow Detectability Curve
- Summarize unit and synthetic injection results (`tests/test_metrics.py`):
  - Clean nightside `C02` Gaussian baseline ($\sigma = 0.55$): accurate $\hat{\sigma}_{\text{MAD}}$ recovery and $\le 3$ false-positive pixels per $40{,}000$ ($<75\text{ ppm}$).
  - Isolated $+8\sigma$ single-pixel proton spikes: $\ge 96\%$ recall on both flat dark-target `C02` and thermal-gradient `C13` scenes, with zero edge bleed from masked `DQF 1–4` defects.
- `[INSERT SYNTHETIC DETECTABILITY CURVE SUMMARY IF TRIGGER B APPLIES: recovery rate vs. injected spike amplitude 3σ–10σ.]`

### 4.2 Event 1 End-to-End Time Series (May 10–11, 2024 GLE #74)
- Compare `XRS-B` (`X5.8` peak at `01:23Z`), `SGPS` $>100\text{ MeV}$ GLE #74 peak (`06:19Z`) and $>10\text{ MeV}$ peak (`09:13Z`) against GOES-16/18 `C02` nightside and `C13` `outlier_rate_ppm`, `dqf_nonzero_frac`, and `bg_noise_mad`.
- `[INSERT QUANTITATIVE SUMMARY FROM Claudiu's event_1 exports.]`

### 4.3 Multi-Event Contrast: SPEs vs. Non-SPE `X4.5` Control vs. Quiet Baseline
- Contrast distributions of `outlier_rate_ppm` and `dqf_nonzero_frac` across `event_1` (hard $>100\text{ MeV}$ spectrum), `event_3` (extreme $>10/>50\text{ MeV}$ fluence), `event_2` (`X8.7` + decaying SEP tail), `control_flare` (`X4.5` with zero SPE), and `baseline`.
- Report moving-block bootstrap $95\%$ CIs for $\Delta\text{ppm} = \text{Event} - \text{Baseline}$ and $\text{Event} - \text{Control}$.

### 4.4 Dual-Satellite Cross-Validation (GOES-16 vs. GOES-18) & Lag Structure
- Evaluate co-temporal correlation across the 144 aligned GOES-16/GOES-18 scan pairs (`data/exports/event_1_g16_g18_alignment.csv`).
- Report lag cross-correlation $r(\Delta t)$ ($\Delta t \in [-180, +180]\text{ min}$) between ABI snow metrics and `proton_gt100`, `proton_gt50`, `proton_gt10`, vs. `xrsb_flux`, alongside circular-shift permutation *p*-values.

### Numbered Figure & Table Plan *(Styled via `src/visualization/plot_style.mplstyle`)*

| Asset | Title & Content | Input Data / Script | Owner |
| :--- | :--- | :--- | :--- |
| **Figure 1** | **Methodology & Synthetic Detector Validation:** (a) Equatorial Pacific ROI geometry (`[-5°, 5°] × [-110°, -100°]`) & G16/G18 viewing footprints; (b) Synthetic $+8\sigma$ spike recovery & `DQF` masking demonstration. | `test_metrics.py` / `make_figures.py` | Claudiu & Lucian |
| **Figure 2** | **Event 1 Multi-Panel Time Series (May 10–11, 2024 GLE #74):** 4-panel stack of `XRS-B`, `SGPS` ($>10/>50/>100\text{ MeV}$), `C13` & nightside `C02` `outlier_rate_ppm`, and `dqf_nonzero_frac` + `bg_noise_mad`. | `goes16_swpc_flux.parquet`, `event_1_*_metrics.parquet` | Claudiu & Lucian |
| **Figure 3** | **Experimental Controls & Dose–Response Comparison:** Nightside `C02` and 24 h `C13` `outlier_rate_ppm` distributions across `baseline`, `control_flare` (`X4.5`), `event_1`, `event_2`, and `event_3` with block-bootstrap $95\%$ CIs. | All 5 window metric exports | Claudiu & Lucian |
| **Figure 4** | **GOES-16 vs. GOES-18 Cross-Validation & Lag Significance:** (a) Co-temporal G16 vs. G18 `outlier_rate_ppm` paired at $\Delta t \approx 1.5\text{ s}$; (b) Proton lag cross-correlation $r(\Delta t)$ vs. circular-shift $95\%/99\%$ null envelope. | `event_1_g16_g18_alignment.csv`, `stats.py` exports | Apor, Claudiu & Lucian |
| **Table 1** | **2024 Event & Control Windows:** Empirical GOES-16 `XRS` & `SGPS` peak fluxes *(completed in Section 2 above)*. | `fetch_swpc_flux.py` | Lucian |
| **Table 2** | **Summary Anomaly & Hypothesis Test Statistics:** Median/IQR `outlier_rate_ppm`, `dqf_nonzero_frac`, bootstrap $\Delta$ CIs, peak lag $\Delta t^*$, and circular-shift *p*-values. | `stats.py` summary CSV | Claudiu |

---

## 5. Discussion & Limitations *(Outline)*

1. **Physical Interpretation:** Compare observed effect sizes against $>100\text{ MeV}$ (`event_1` GLE #74) vs. $>10\text{–}50\text{ MeV}$ (`event_3`) spectra to infer effective shielding cutoff energy on ABI focal planes, contrasted against the null response during `control_flare` (`X4.5`).
2. **Operational L1b Resilience vs. Residual Leakage:** Discuss how NOAA's on-board impulse rejection and L1b calibration/flagging behave during S2–S3 storms, framing any subtle/null `DQF == 0` signal rigorously via our synthetic detectability floor.
3. **Limitations & Scope:**
   - Off-disk space pixels are deterministically masked in L1b (`_FillValue = 4095`, `DQF = -1`), restricting analysis to on-disk dark targets (`C02` nightside ~10.5 h/day; `C13` ocean 24 h/day).
   - EUMETSAT MSG/HRSEVIRI (`EO:EUM:DAT:MSG:HRSEVIRI`, `IR_108` & `VIS006`) archive structure and OAuth2 access were verified diagnostically (`src/ingestion/eumetsat_client.py`), while quantitative cross-platform time-series validation uses the 144 paired GOES-16/GOES-18 ABI scans (`Trigger C`).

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
