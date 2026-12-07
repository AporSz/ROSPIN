# How we measured bright-pixel outliers

## 1. Scope

We compared GOES-16 and GOES-18 Advanced Baseline Imager (ABI) Level-1b radiances with one-minute GOES-16 X-ray and proton observations. A positive local residual is a candidate image anomaly. We have no independent labels for particle strikes, so these data cannot measure how often operational quality flags miss them.

## 2. Image selection

Direct inspection of GOES-16 `ABI-L1b-RadF` scans from May 10, 2024 (`2024/131/03/`, `03:00 UTC`) across Band 13 (`C13`, $10.3\ \mu\text{m}$ IR) and Band 2 (`C02`, $0.64\ \mu\text{m}$ VNIR) showed that the sampled corner contained only fill values.

- **Decoded (`mask_and_scale=True`):** 100% of off-disk corner pixels (`Rad[0:50, 0:50]`) decode to `NaN`, with `DQF = NaN`.
- **Raw unscaled (`mask_and_scale=False`):** 100% of off-disk corner pixels hold integer sentinel `_FillValue = 4095` (`int16`) and `DQF = -1` (`_FillValue = -1`).

We therefore used on-disk Pacific scenes. We kept each band on its native grid to avoid smoothing away individual pixels. Cloud edges and scene texture can still produce outliers.

| ABI band | Wavelength | Nadir sampling | Analysis selection |
|---|---:|---:|---|
| C02, visible | 0.64 μm | 0.5 km | Centre solar zenith angle >90° at scan time. Radiance standard deviation is diagnostic only. |
| C13, infrared | 10.3 μm | 2 km | Day and night, using all available scans. |

## 3. Pixel selection and detection

A pixel enters the on-disk denominator when radiance and the data quality flag (DQF) are finite and DQF is nonnegative. We divide each flag count by this denominator. The outlier calculation uses only eligible pixels with DQF equal to zero. For the local median filter we replace other pixels with the eligible scene median and extend edge pixels by nearest-neighbour replication. This replacement can influence nearby residuals.

On the median-filled radiance array $\tilde{R}$, the residual at each eligible pixel is

$$r_{i,j} = \tilde{R}_{i,j} - \operatorname{Median}_{3 \times 3}(\tilde{R})_{i,j}$$

Restricting $r$ to `DQF == 0` pixels ($r_{\text{good}}$) with median $\tilde{r} = \operatorname{median}(r_{\text{good}})$, background high-frequency sensor/scene noise is estimated via the normalized Median Absolute Deviation (MAD):

$$\hat{\sigma}_{\text{MAD}} = 1.4826 \times \operatorname{median}\!\left(|r_{\text{good}} - \tilde{r}|\right)$$

We count a pixel when its residual exceeds the residual median by more than five times this scale. The rate is one million times the count divided by the number of eligible pixels. With fewer than 25 eligible pixels the rate is undefined. With a zero or nonfinite scale the implementation returns zero detections. Normalization adjusts for pixel count while leaving differences in viewing geometry and spatial resolution.

The seeded tests in [test_metrics.py](../tests/test_metrics.py) check total counts in simulated noise and a thermal gradient. They do not match each detection to an injected location. [Figure 1](../figures/figure_1_method_and_injection.png) shows a separate simulation with a fixed threshold of five times the known background standard deviation, 20 trials per amplitude and seed 42.

## 4. Geography and coverage

All scenes span 5°S to 5°N. Event 1 uses the historical 95°W–85°W region on both platforms. All other windows use 110°W–100°W on GOES-16. See the [coverage audit](../data/exports/ingestion_audit.csv) for stored bounds, satellite coverage and missing scans. We retained the original observations without filling the June 8 gaps. The GOES-16/18 timing manifest covers Event 1 only. EUMETSAT archive access returned HTTP 403, so those data do not contribute to the analysis.

## 5. Event windows and space weather

[Table 1](paper_draft.md#2-event-selection-and-space-weather-measurements) reports the five UTC windows from [the configuration](../config/config.yaml) and their peaks. The [flux reader](../src/ingestion/fetch_swpc_flux.py) discards XRS-B samples with nonzero quality flags. It estimates proton flux above 10, 50 and 100 MeV using differential channels, sensor-specific energy bounds, interpolation and extrapolation to 500 MeV, plus the measured integral channel above 500 MeV. NOAA describes the [XRS](https://www.ncei.noaa.gov/products/goes-r-extreme-ultraviolet-xray-irradiance) and [SGPS](https://www.ncei.noaa.gov/products/goes-r-space-environment-in-situ) channels. The reconstructed peaks need independent validation.

## 6. Statistical interpretation

The [statistics code](../src/analysis/stats.py) groups scans by event, platform and band and joins the nearest flux record within five minutes. It draws 500 bootstrap samples in circular blocks of six observations for each mean. The intervals do not quantify differences between groups.

For each of four predictors the program searches 37 row offsets (−18 to +18) and records the correlation with largest absolute magnitude. Positive offsets mean that the predictor leads. The conversion to minutes assumes uninterrupted ten-minute sampling. Daylight exclusion in Event 2 C02 and the two gaps in Event 3 C13 break this assumption. Six-row bootstrap blocks can cross the same gaps.

The reported pair count and two-sided circular-shift test use zero lag. The test compares the original correlation with 500 nonzero circular shifts of the predictor. It does not repeat the lag search. Both procedures use seed 42. [Table 2](paper_draft.md#44-lag-search-and-zero-lag-tests) labels these quantities separately. Testing a selected peak requires repeating the search for each permutation on a time grid that preserves missing observations.
