# Demo Day Judge Q&A Defense Notes

> **How to use this sheet:** Each question starts with a punchy **30-second spoken response** (~70–85 words) followed by concise data-backed backup facts and exact code/figure references for follow-up probing.

---

## Q1: "How do you know these spikes aren't high-altitude clouds, ocean glint, or lightning?"

**30-Second Answer:**
> "We eliminate terrestrial false positives with four independent layers. First, `C02` is strictly gated to nightside solar zenith angles (`SZA > 90°`, deep night `> 105°`) over an island-free equatorial Pacific box more than 1,000 km from land—so ocean glint and sunlit clouds cannot enter. Second, our 3×3 local-median filter suppresses smooth thermal gradients. Third, connected-component morphology separates 1-pixel hits and narrow proton streaks from broad cloud plumes. Finally, our GOES-16 vs. GOES-18 cross-validation checks spatial non-overlap: real clouds or lightning appear at the same `(lat, lon)` on both satellites simultaneously, whereas proton hits strike random pixels independently on each focal plane while rising together in time."

**Technical Backup:**
- **Code/Data:** `src/analysis/metrics.py` (`roi_center_solar_zenith_deg > 90`, `3×3` median residual), `src/ingestion/align_goes_crossval.py` (144 paired G16/G18 scans within `≤ 1.7 s`), and `figures/figure_5_detector_snow_stamp.png` (clean deep-night `baseline` at `0.0 ppm` vs. isolated May 11 GLE #74 hits at `SZA > 150°`).
- **Lightning check:** Geostationary lightning flashes illuminate broad optical cloud tops (tens of contiguous 0.5 km pixels in `C02`) rather than isolated single-pixel or 1-pixel-wide oblique streaks over clear ocean.

---

## Q2: "Why didn't the X4.5 solar flare (`control_flare`) trigger anomalies if solar flares emit intense radiation?"

**30-Second Answer:**
> "Because solar flare X-rays are electromagnetic photons, not penetrating particles. The ABI telescope baffles, scan mirror, optics, and cryostat housing act as roughly 2 to 4 millimeters of aluminum-equivalent shielding. Soft X-ray photons in the GOES `XRS-B` band (0.1–0.8 nm, 1.5–12 keV) have micrometer-scale attenuation lengths—they are absorbed completely at the front aperture and spectral filters. Only energetic protons above roughly 30 to 50 MeV can punch through that shielding into the silicon `C02` and HgCdTe `C13` focal planes. During our May 6 `X4.5` control flare at 06:35 UTC, `SGPS` >10 MeV protons remained flat at the 0.7–0.8 pfu cosmic-ray floor, so zero excess snow is exactly what physics predicts."

**Technical Backup:**
- **Data:** `docs/paper_draft.md` Table 1 & `docs/methods.md` (*Proton Penetration & Shielding Physics*): `control_flare` (`2024-05-05T18:00Z`–`05-06T18:00Z`) hits `XRS-B = 4.46 × 10⁻⁴ W m⁻²` (`X4.5`) right near `07:00 UTC` Pacific local midnight while `>10 MeV` protons stay `< 0.8 pfu` (identical to `baseline` at `0.89 pfu`), in sharp contrast to `event_1` (`GLE #74`, hard `>100 MeV` surge) and `event_3` (June 8 high-fluence storm).

---

## Q3: "Isn't a 10-minute time series heavily autocorrelated, inflating Pearson correlation p-values?"

**30-Second Answer:**
> "Yes—both solar proton ramps and 10-minute cloud fields have strong serial autocorrelation, so naive i.i.d. Pearson *p*-values would dramatically overstate significance. That is exactly why we never use i.i.d. tests. Instead, `stats.py` computes moving-block bootstrap 95% confidence intervals (60-minute blocks, 500 resamples) to preserve local temporal persistence, evaluates lag correlations against 500 circular time-shift permutations that preserve the exact autocorrelation and power spectrum of both time series, and applies Benjamini–Hochberg false discovery rate (`fdr_q_value`) correction across all event–band–predictor tests."

**Technical Backup:**
- **Code/Data:** `src/analysis/stats.py` (`block_bootstrap_ci`, `circular_shift_permutation_test`, `compute_lag_crosscorr`) and `data/exports/stats_summary.csv` (seed = `42`, `block_size_scans = 6`, `n_resamples = 500`, `n_permutations = 500`).
- **Scientific Honesty Point:** We explicitly report exploratory vs. FDR-significant associations—for example, in the initial 48-row audit, a raw `p = 0.0419` did *not* survive multiplicity correction, demonstrating that our statistical guardrails reject false positives rather than cherry-picking peaks.

---

## Q4: "Why use GOES-16 vs. GOES-18 instead of Meteosat/SEVIRI?"

**30-Second Answer:**
> "We actually built a full EUMETSAT OAuth2 client and `satpy` HRSEVIRI diagnostic (`eumetsat_client.py`), verified the `EO:EUM:DAT:MSG:HRSEVIRI` collection, and hit an upstream HTTP 403 archive-licensing restriction on bulk retrieval. Following our pre-planned Trigger C fallback, we pivoted to public anonymous NOAA S3 access for GOES-16 (75.2°W) and GOES-18 (137.0°W). That pivot turned out to be scientifically stronger: both satellites fly identical ABI sensors, scan within 1.7 seconds of each other, and view our 105°W equatorial Pacific box symmetrically at roughly 34° viewing zenith angle (slant-path factor sec θ_v ≈ 1.21)."

**Technical Backup:**
- **Code/Data:** `src/ingestion/eumetsat_client.py`, `src/ingestion/align_goes_crossval.py`, `data/exports/event_1_g16_g18_alignment.csv`, and `docs/methods.md` Section 4 (*Viewing Geometry Symmetry*).
- **Bonus point:** Unlike a GOES vs. Meteosat comparison—which views opposite hemispheres with different instruments and different local solar times—GOES-16 and GOES-18 observe the *exact same ocean target at the exact same local midnight* (`07:00 UTC`), cleanly isolating focal-plane effects from scene differences.

---

## Q5: "Why are `C02` and `C13` responding differently?"

**30-Second Answer:**
> "Because `C02` and `C13` are physically distinct focal-plane modules with very different spatial resolution, active detector volume, and scene background floors. `C02` (0.64 µm VNIR) is a silicon detector at 0.5 km resolution—16 times more pixels per square degree than `C13`—and drops to a clean, zero-centered dark readout floor at night (`σ_MAD ≈ 0.55–0.71`), letting single-pixel proton spikes stand out cleanly. `C13` (10.3 µm IR) is a cryogenically cooled HgCdTe detector at 2.0 km resolution that emits thermal radiance 24 hours a day, where sharp convective cloud-top temperature edges dominate local 3×3 spatial variance."

**Technical Backup:**
- **Numbers:** Full-disk grids are `21696 × 21696` (`C02`) vs. `5424 × 5424` (`C13`), normalized via `outlier_rate_ppm` (`16×` pixel-density ratio preserved without resampling).
- **Detector physics:** Differences in pixel pitch, active depletion depth, readout integration/despiking electronics, and saturation ceilings mean ionizing charge deposition manifests with different amplitude-to-noise ratios in Si VNIR vs. cooled HgCdTe IR arrays.

---

## Q6: "What is the practical value for weather forecasting?"

**30-Second Answer:**
> "Our pipeline delivers two zero-hardware operational benefits for NOAA/NESDIS and EUMETSAT. First, running this millisecond-latency 3×3 MAD and streak filter on live nightside `C02` streams turns existing meteorological imagers into real-time 'secondary dosimeters' that monitor ionizing particle hits directly inside the optical cryostat at geostationary orbit—adding zero mass, power, or downlink cost. Second, it serves as an automated Level-1b/Level-2 pre-filter during severe S2–S4 radiation storms, flagging transient proton snow before it injects false cold cloud-top spikes, convective overshooting-top artifacts, or nighttime sea-surface temperature errors into operational NWP radiance assimilation."

**Technical Backup:**
- **Operational deployment:** Uses only existing standard `ABI-L1b-RadF` `Rad` and `DQF` fields (`src/analysis/metrics.py` + `src/visualization/make_snow_stamp.py`), runs in fractions of a second per cropped sector, and scales directly to next-generation EUMETSAT MTG-FCI streams once operational archives open.
