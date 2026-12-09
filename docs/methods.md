# How we measured bright-pixel outliers

## 1. Scope

We compared GOES-16 and GOES-18 Advanced Baseline Imager (ABI) Level-1b radiances with one-minute GOES-16 X-ray and proton observations. A positive local residual is a candidate image anomaly. We have no independent labels for particle strikes, so these data cannot measure how often operational quality flags miss them.

## 2. Physical motivation and image selection

### 2.1 Proton penetration and shielding physics

The optical assembly, stray-light baffles, and cryostat/focal-plane enclosure of the GOES-16/18 Advanced Baseline Imager (ABI) present an effective shielding thickness of roughly **$2\text{–}4\text{ mm}$ aluminum equivalent** ($\approx 0.5\text{–}1.1\ \text{g cm}^{-2}$). Under standard proton stopping-power (Bethe–Bloch / CSDA range) scaling in aluminum, protons require kinetic energies of **$\gtrsim 30\text{–}50\text{ MeV}$** to penetrate through the instrument housing and reach the active detector arrays—specifically the silicon (Si) VNIR focal-plane module (`C02`, $0.64\ \mu\text{m}$) and the cooled HgCdTe longwave infrared focal-plane module (`C13`, $10.3\ \mu\text{m}$).

This shielding threshold motivates the physical controls in our experimental design:
- **Soft X-ray flare photons (`control_flare`, non-SPE `X4.5`):** Photons in the GOES `XRS-B` band ($0.1\text{–}0.8\ \text{nm}$, $\sim 1.5\text{–}12\text{ keV}$) have micrometer-scale attenuation lengths in optical coatings and metallic structures; they are absorbed by the front scan mirror, telescope optics, and spectral bandpass filters and therefore cannot generate direct focal-plane "snow."
- **Penetrating SPE protons (`event_1`–`event_3`):** Hard $>50\text{ MeV}$ and relativistic $>100\text{ MeV}$ solar energetic protons can traverse the optical housing omnidirectionally and deposit localized ionizing charge tracks (single-pixel spikes at normal incidence or short multi-pixel streaks at oblique incidence) inside active detector depletion volumes.

### 2.2 Off-disk space masking (Plan B guardrail)

An intuitive baseline for isolating pure focal-plane readout and radiation noise is to sample deep-space pixels outside Earth's limb in full-disk (`RadF`) frames. Direct inspection of GOES-16 `ABI-L1b-RadF` scans from May 10, 2024 (`2024/131/03/`, `03:00 UTC`) across Band 13 (`C13`, $10.3\ \mu\text{m}$ IR) and Band 2 (`C02`, $0.64\ \mu\text{m}$ VNIR) demonstrated that off-disk space pixels contain **no usable detector noise** in published L1b products—the sampled corner contained only fill values:

- **Decoded (`mask_and_scale=True`):** 100% of off-disk corner pixels (`Rad[0:50, 0:50]`) decode to `NaN`, with `DQF = NaN`.
- **Raw unscaled (`mask_and_scale=False`):** 100% of off-disk corner pixels hold integer sentinel `_FillValue = 4095` (`int16`) and `DQF = -1` (`_FillValue = -1`).

We therefore used on-disk Pacific scenes and retained each band on its native grid to avoid smoothing away individual pixels. Cloud edges and scene texture can still produce outliers.

| ABI band | Wavelength | Nadir sampling | Analysis selection |
|---|---:|---:|---|
| C02, visible | 0.64 μm | 0.5 km | Centre solar zenith angle >90° at scan time. Radiance standard deviation is diagnostic only. |
| C13, infrared | 10.3 μm | 2 km | Day and night, using all available scans. |

## 3. Pixel selection, detection, and empirical recovery

A pixel enters the on-disk denominator when radiance and the data quality flag (DQF) are finite and DQF is nonnegative. We divide each flag count by this denominator. The outlier calculation uses only eligible pixels with DQF equal to zero. For the local median filter we replace other pixels with the eligible scene median and extend edge pixels by nearest-neighbour replication. This replacement can influence nearby residuals.

On the median-filled radiance array $\tilde{R}$, the residual at each eligible pixel is

$$r_{i,j} = \tilde{R}_{i,j} - \operatorname{Median}_{3 \times 3}(\tilde{R})_{i,j}$$

Restricting $r$ to `DQF == 0` pixels ($r_{\text{good}}$) with median $\tilde{r} = \operatorname{median}(r_{\text{good}})$, background high-frequency sensor/scene noise is estimated via the normalized Median Absolute Deviation (MAD):

$$\hat{\sigma}_{\text{MAD}} = 1.4826 \times \operatorname{median}\!\left(|r_{\text{good}} - \tilde{r}|\right)$$

Positive candidate spikes are counted where $r_{\text{good}} - \tilde{r} > 5\,\hat{\sigma}_{\text{MAD}}$ (`outlier_count_5sig`). To compare `C02` ($16\times$ denser pixel grid) directly against `C13` and across slightly differing satellite viewing footprints, counts are normalized to parts per million (ppm) of unflagged pixels:

$$\text{Outlier Rate (ppm)} = \frac{N_{>5\sigma}}{N_{\text{good}}} \times 10^6$$

With fewer than 25 eligible pixels the rate is undefined. With a zero or nonfinite scale the implementation returns zero detections. Normalization adjusts for pixel count while leaving differences in viewing geometry and spatial resolution.

The seeded unit tests in [test_metrics.py](../tests/test_metrics.py) check total counts in simulated noise and a thermal gradient; they do not match every detection to an injected location. Figure 1 instead estimates empirical recovery from the baseline G16 scenes: 72 nightside C02 scans and all 144 C13 scans. At each scan, the detector's local-median residual and robust MAD scale are computed once. Deterministic random locations are selected from finite DQF-0 pixels away from baseline detections, then isolated one-pixel and 2×2 positive signals are added from +2 to +15 scan-MAD σ. An isolated injection is recovered when its target pixel exceeds the `>5 MAD σ` rule; a 2×2 injection is fully recovered only when all four injected pixels exceed it. Each amplitude/shape point uses 1,728 trials for C02 and 3,456 for C13, with 95% Wilson binomial intervals. At +5σ the measured recovery is 42.19% (C02 one-pixel), 0.12% (C02 2×2), 30.61% (C13 one-pixel), and 0.90% (C13 2×2); at +8σ it is 100%, 100%, 94.99%, and 87.30%. Mean baseline candidate-outlier rates are 220.50 ppm (C02) and 60,474.32 ppm (C13). Since these scenes lack independent ground-truth labels, those rates are scene candidates, not confirmed false detections. Injection sites and the robust scale are held fixed across trials; the injected values are not used to re-estimate the scene MAD. Full values and intervals are in [`empirical_spike_recovery.csv`](../data/exports/empirical_spike_recovery.csv).

## 4. Geography, viewing geometry, and coverage

All five windows and both satellites use the locked equatorial Pacific ROI from 5°S to 5°N and 110°W to 100°W:

- **Landmass and island avoidance:** Shifting west of $[-95^\circ, -85^\circ]$ excludes the Galápagos Archipelago ($1.4^\circ\text{S}–1.7^\circ\text{N}$, $92.0^\circ\text{W}–89.2^\circ\text{W}$), volcanic orographic cloud wakes, and South American coastal upwelling fronts, keeping every pixel $>1{,}000\text{ km}$ from land.
- **Symmetric geostationary viewing geometry & slant path:** Centered at $(0^\circ\text{N}, 105^\circ\text{W})$, the ROI sits nearly equidistant in longitude between GOES-16 East ($75.2^\circ\text{W}$, $|\Delta\lambda| \approx 29.8^\circ$) and GOES-18 West ($137.0^\circ\text{W}$ operational slot; ABI fixed-grid origin $137.2^\circ\text{W}$, $|\Delta\lambda| \approx 32.0^\circ$). Both spacecraft observe the ROI center at a **$\sim 34^\circ$ viewing zenith angle** ($\theta_v \approx 34^\circ$), yielding a matched slant-path factor **$\sec(\theta_v) \approx 1.21$** across atmospheric optical depth and instrument viewing/shielding geometry (fixed-grid scan angles $|x| \in [0.073, 0.104]\text{ rad}$). Note that each satellite retains its own projection and viewing perspective; shared ROI bounds do not imply identical pixel footprints.
- **Local solar midnight & SPE peak alignment:** Local solar midnight at $105^\circ\text{W}$ occurs at **`07:00 UTC`**, placing the `SZA > 90°` nightside window (~`01:00–13:00 UTC`, with deep astronomical darkness `SZA > 105°` across ~`02:00–12:00 UTC`) squarely across the May 11, 2024 `02:00–10:00 UTC` Ground Level Enhancement (GLE #74) and S2–S3 proton peak.

Projection-corrected NetCDFs are stored through the canonical `data/processed` link, backed by `/mnt/drive2/rospin/processed`; the canonical `data/raw_tmp` link points to `/mnt/drive2/rospin/raw_tmp`. The [coverage audit](../data/exports/ingestion_audit.csv) records the configured and stored ROI, satellite coverage and missing scans. The `event_3` G16 C13 observations at `05:10Z` and `09:10Z` remain unavailable in NOAA's archive. All five windows have G16/G18 alignment manifests (718 paired scan times; max offset 1.7 s in `event_1` and 3.8 s across all windows) and full common geographic support in the configured ROI (`g16_g18_spatial_independence.csv`). EUMETSAT archive access returned HTTP 403, so those data do not contribute to the analysis.

## 5. Event windows and space weather

[Table 1](paper_draft.md#2-event-selection-and-space-weather-measurements) reports the five UTC windows from [the configuration](../config/config.yaml) and their peaks. The [flux reader](../src/ingestion/fetch_swpc_flux.py) discards XRS-B samples with nonzero quality flags. It estimates proton flux above 10, 50 and 100 MeV using differential channels, sensor-specific energy bounds, interpolation and extrapolation to 500 MeV, plus the measured integral channel above 500 MeV. NOAA describes the [XRS](https://www.ncei.noaa.gov/products/goes-r-extreme-ultraviolet-xray-irradiance) and [SGPS](https://www.ncei.noaa.gov/products/goes-r-space-environment-in-situ) channels. The cached `AvgIntProtonFlux` variable is the P11 `>500 MeV` channel, not an official `>=10 MeV` integral channel. Its comparison with reconstructed `proton_gt10` is therefore only a consistency check: there are 14,391 paired minutes, Pearson r is -0.0377 over the full cache, and reconstructed `>10 MeV` is at least the measured `>500 MeV` flux for all matched minutes. The latter follows from the estimate's integration range and does not independently validate its calibration or spectral assumptions. Per-day and aggregate metrics are in [`swpc_integral_validation.csv`](../data/exports/swpc_integral_validation.csv).

## 6. Statistical interpretation

The [statistics code](../src/analysis/stats.py) groups scans by event, platform and band and joins the nearest flux record within five minutes. It draws 500 bootstrap samples in circular blocks of six observations for each mean. The intervals do not quantify differences between groups.

For each of four predictors the program searches 37 row offsets (−18 to +18) and records the correlation with largest absolute magnitude. Positive offsets mean that the predictor leads. The conversion to minutes assumes uninterrupted ten-minute sampling. Daylight exclusion in Event 2 C02 and the two gaps in Event 3 C13 break this assumption. Six-row bootstrap blocks can cross the same gaps.

The reported pair count and two-sided circular-shift test use zero lag. The test compares the original correlation with 500 nonzero circular shifts of the predictor. It does not repeat the lag search. Both procedures use seed 42. Benjamini-Hochberg adjusted `fdr_q_value` values are computed across all 80 zero-lag tests in the exported summary. [Table 2](paper_draft.md#44-lag-search-and-zero-lag-tests) reports the nominal p-value and adjusted q-value separately; neither tests the selected lag peak. Testing a selected peak requires repeating the search for each permutation on a time grid that preserves missing observations.

## 7. Supplementary diagnostics

To address the baseline statistical and sensor caveats without altering the verified baseline exports (`stats_summary.csv`), three supplementary modules extend the pipeline:

1. **GOES-18 spacecraft-matched SGPS archive (`fetch_swpc_flux.py --satellite both`):** Retrieves GOES-18 (`137.0°W`) `xrsf-l2-avg1m_science` and `sgps-l2-avg1m` daily NetCDFs using the same differential integration scheme and exports [`g16_vs_g18_sgps_comparison.csv`](../data/exports/g16_vs_g18_sgps_comparison.csv).
2. **Gap-aware UTC lags, max-lag permutations, deep-night `C02` & event contrasts (`stats.py --enhanced`):** Reindexes each 24-hour window onto an explicit 144-slot 10-minute UTC grid (`NaN` for missing cadences and excluded daylight/twilight frames), repeats the full `[-18, +18]` lag search inside every circular shift outside a symmetric `2 * max_lag` guard band (`max_lag_p_value`, `max_lag_fdr_q_family`), evaluates deep astronomical darkness (`SZA >= 105°`) and `single_pixel_rate_ppm` alongside total `outlier_rate_ppm`, and computes direct moving-block bootstrap 95% difference CIs for `Δ(event − baseline)` and `Δ(event − control_flare)` ([`enhanced_stats_summary.csv`](../data/exports/enhanced_stats_summary.csv), [`event_contrasts.csv`](../data/exports/event_contrasts.csv), and Figure 7).
3. **Opt-in nightside `C02` fixed-pattern ADC de-striping (`metrics.py --destripe-c02`, `make_destripe_figure.py`):** Subtracts sigma-clipped (`±3σ_MAD`) per-column and per-row mean offsets on finite `DQF == 0` pixels before the $3 \times 3$ local-median filter, suppressing >99.6% of sub-ADC-step column readout striping without ringing around bright radiation hits (Figure 6).
