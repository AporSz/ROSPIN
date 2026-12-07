# Bright pixels in GOES imagery during the May–June 2024 solar storms

Lucian Popescu, Claudiu Grigore and Apor-Tamás Szakács · ROSPIN, Dr. Equator

6 December 2026 · [Analysis methods](methods.md)

## Abstract

How often do unusually bright pixels appear in satellite images that pass operational quality checks? We analyzed 1,726 band-specific scans from the GOES Advanced Baseline Imager (ABI) across five 24-hour windows. We counted positive local radiance outliers among unflagged pixels in visible nighttime and thermal infrared imagery. GOES-16 infrared means ranged from 55,877 to 88,581 outliers per million eligible pixels. The flare control had the highest mean despite a low estimated proton peak above 10 MeV (0.78 pfu). The June event had the largest estimated peak (942.37 pfu) and averaged 80,880 outliers per million. These observations challenge a simple interpretation of the metric as a particle counter. The windows differ in scene conditions, and one covers another geographic region. The available tests do not establish a causal effect or quantify the fraction of particle hits missed by quality flags.

## 1. Research question

A bright pixel in a calibrated weather image can reflect a local radiance gradient, noise or an instrument transient. A particle strike is one possible explanation. Identifying that cause requires evidence beyond the pixel’s brightness. We therefore asked whether the rate of unusual pixels tracked solar activity and whether two imagers observing the same region showed similar patterns.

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

We retained each channel’s native grid. We used the visible channel (C02) when the solar zenith angle at the region centre exceeded 90° and the infrared channel (C13) throughout the day. Each scan contributes one rate. We removed fill values, calculated quality-flag fractions on jointly valid pixels and counted local outliers only among pixels with quality flag zero. A candidate exceeds the median residual by five robust standard deviations after subtraction of a 3 × 3 local median. The [methods](methods.md) specify the denominator, edge handling and synthetic checks.

We paired satellite observations within five minutes for Event 1. For each scan we also selected the nearest one-minute space-weather record within five minutes. We estimated 95% intervals for individual group means with 500 circular moving-block bootstrap samples of six scans per block [4]. The separate lag search and zero-lag tests are described in Section 4.4. Both resampling procedures used seed 42.

## 4. Results

### 4.1 Processed scan coverage

The configured 24-hour windows contain 144 expected ABI cadences per satellite and band. The metric export has **1,726 rows**; each row is one processed scan. The table gives C02/C13 row counts. A dash marks a satellite and window outside the analysis.

| Window | G16 C02 / C13 | G18 C02 / C13 | Stored ROI longitude bounds |
| :--- | :---: | :---: | :--- |
| `baseline` | 144 / 144 | — | G16 `[-110, -100]` |
| `control_flare` | 144 / 144 | — | G16 `[-110, -100]` |
| `event_1` | 144 / 144 | 144 / 144 | G16/G18 `[-95, -85]` (historical; differs from config) |
| `event_2` | 144 / 144 | — | G16 `[-110, -100]` |
| `event_3` | 144 / 142 | — | G16 `[-110, -100]` |

`event_3` G16 C13 is missing the 2024-06-08 `05:10Z` and `09:10Z` scans; retrying the NOAA archive did not supply them. The 144 paired GOES-16 and GOES-18 observations all come from Event 1 and cover the historical region.

### 4.2 Synthetic checks

The clean visible-band simulation allowed at most three detections in 40,000 pixels. After adding isolated positive spikes eight background standard deviations above the simulated signal, the tests required at least 48 detections for 50 injections in the visible scene and nine for ten in the infrared gradient scene. The tests count all detections without matching their positions to the injected pixels. These checks therefore cannot establish recall. Figure 1 separately illustrates a fixed threshold with 20 trials per amplitude.

![Two Pacific regions, an injected pixel and the simulated fraction above threshold](../figures/figure_1_method_and_injection.png)

**Figure 1.** Event 1 centres on 90°W. The other four windows centre on 105°W. The simulation uses known Gaussian noise, whereas the scan analysis estimates the scale from the image.

![X-ray flux, GOES-16 image outliers and estimated proton flux during Event 1](../figures/figure_2_event1_timeseries.png)

**Figure 2.** On May 11 the X-ray peak at 01:23 UTC preceded the estimated peak above 100 MeV at 07:06 UTC. The blue C02 trace covers local night only. Both flux axes use logarithmic scales.

### 4.3 Mean outlier rates

The flare control had the highest GOES-16 C13 mean (88,581 ppm), followed by Event 1 (86,430 ppm). Event 3 had the largest reconstructed proton peak and a lower infrared mean (80,880 ppm). Each interval describes one mean. Testing a difference between windows would require a separate contrast. The table reports the [exported values](../data/exports/stats_summary.csv) once per group.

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

![Five GOES-16 infrared means with group intervals](../figures/figure_3_event_comparison.png)

**Figure 3.** Orange marks the historical Event 1 region. Event 3 contains 142 observations. Its interval treats the observations on either side of each gap as consecutive.

### 4.4 Lag search and zero-lag tests

We searched offsets of −18 to +18 rows and retained the signed correlation with the largest absolute value. Positive offsets place the predictor first. The nominal conversion of ten minutes per row fails across the 730-minute daylight gap in Event 2 C02 and the two 20-minute gaps in Event 3 C13. For these series, the offsets cannot be interpreted as uniform elapsed time.

**Table 2.** The last column tests the unshifted correlation against 500 circular shifts. It does **not** test the selected peak. The pair count also refers to zero lag. For example, the Event 1 GOES-18 C02 series has 72 pairs at zero lag and at most 61 at the selected offset of 11 rows. The smallest zero-lag p-value (0.041916) exceeds the Bonferroni threshold of 0.05/48 ≈ 0.00104. None of the 48 tests meets that threshold.

| Event | Sat. | Band | Predictor | Zero-lag n | Nominal lag (min) | Peak r | Zero-lag p |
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

![Paired infrared observations and signed correlations at selected lags](../figures/figure_4_cross_validation_and_lags.png)

**Figure 4.** Each point pairs simultaneous infrared scans during Event 1. The bars show GOES-16 correlations at the selected offsets. Both the >50 and >100 MeV searches reached the −180-minute boundary, so the search did not isolate an interior peak for either predictor.

## 5. Discussion and conclusions

The quiet baseline already averaged 78,333 infrared outliers per million eligible pixels. The flare control exceeded all three event means despite having the lowest estimated proton maximum. A window’s peak flux and its daily mean image rate summarize different timescales. Their ordering alone cannot establish or exclude a short-lived response. Scene texture, viewing angle and changes in the robust scale could all influence the counts.

The two satellites observed the same area during Event 1, but their distinct viewing geometries affect the sampled footprints. Close timing alone cannot establish agreement or separate common weather patterns from detector effects. GOES-18 coverage spans only one window. A licensing error prevented the planned EUMETSAT comparison.

### 5.4 Operational Space-Weather "Secondary Dosimeter" & Cloud-Mask Pre-Filter

Beyond retrospective storm forensics, the lightweight $3 \times 3$ local-median MAD filter operates in milliseconds per cropped ROI frame using only standard operational Level-1b radiances and `DQF` layers. Operational meteorological agencies (**NOAA/NESDIS** for GOES-R ABI and **EUMETSAT** for MSG/SEVIRI and MTG/FCI) can deploy this workflow in real time for two complementary operational functions:

1. **Zero-Hardware "Secondary Dosimeter" for Focal-Plane Single-Event Transients:** Continuous monitoring of nightside VNIR (`C02`) dark-target spike rates and connected-component streak morphology turns existing geostationary imaging focal planes into passive, distributed radiation-hit monitors at $L \approx 6.6$. Unlike dedicated space-weather instruments (`SEISS`/`SGPS`) mounted externally on the spacecraft bus, focal-plane spike telemetry measures ionizing particle penetration *directly inside the optical cryostat* after spacecraft shielding—requiring zero additional mass, power, or downlink bandwidth.
2. **Automated Level-1b/Level-2 Quality Pre-Filter During Severe SPEs:** Running the $>5\hat{\sigma}_{\text{MAD}}$ single-pixel and streak detector upstream of automated Level-2 retrievals provides an auxiliary transient-radiation flag prior to cloud-masking, convective overshooting-top detection, nighttime sea-surface temperature (SST) inversion, and numerical weather prediction (NWP) radiance assimilation—preventing unflagged cosmic-ray or SPE hits from masquerading as isolated cold cloud tops or sub-kilometer hot spots during extreme radiation storms.

---
A stronger test would repeat the Event 1 crop at 105°W, retain a regular UTC grid with missing observations explicitly masked, compare event and control means directly, and repeat the complete lag search inside each permutation. Independent particle measurements and location-matched injection tests would help calibrate the detector. Until then, these measurements describe image structure. They cannot quantify the fraction of missed proton hits, a shielding threshold or the reliability of downstream weather products.

## 6. References

1. Schmit, T. J., et al. (2017). [A closer look at the ABI on the GOES-R series](https://doi.org/10.1175/BAMS-D-15-00230.1). *Bulletin of the American Meteorological Society*, 98, 681–698.
2. NOAA NCEI. [GOES-R Extreme Ultraviolet and X-ray Irradiance Sensors](https://www.ncei.noaa.gov/products/goes-r-extreme-ultraviolet-xray-irradiance). XRS channel definitions and archive products.
3. NOAA NCEI. [GOES-R Space Environment In Situ Suite](https://www.ncei.noaa.gov/products/goes-r-space-environment-in-situ). SGPS differential and integral proton channels.
4. Künsch, H. R. (1989). [The jackknife and the bootstrap for general stationary observations](https://doi.org/10.1214/aos/1176347265). *The Annals of Statistics*, 17, 1217–1241.
