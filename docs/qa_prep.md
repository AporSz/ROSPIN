# Demo Day Judge Q&A Defense Notes

> **How to use this sheet:** Each question starts with a punchy **30-second spoken response** (~70–85 words) followed by concise data-backed backup facts and exact code/figure references for follow-up probing. All statistics are synced to the final 2,878-scan, 80-row PR #21 exports.

---

## Q1: "How do you know these spikes aren't high-altitude clouds, ocean glint, or lightning?"

**30-Second Answer:**
> "We apply three active suppression layers—and we audit spatial overlap directly rather than assuming it away. First, `C02` is strictly gated to nightside solar zenith angles (`SZA > 90°`, deep night `≥ 105°`) over an island-free equatorial Pacific box more than 1,000 km from land, eliminating daytime glint. Second, the 3×3 local-median filter removes smooth radiance gradients, and connected components separate 1-pixel hits from multi-pixel clusters. Third, our GOES-16 vs. GOES-18 geographic overlap audit shows mean spatial Jaccard values of 0.43–0.55—meaning shared cloud or surface texture still contributes heavily, so we report these as candidate anomalies rather than proven particle hits."

**Technical Backup:**
- **Code/Data:** `src/analysis/metrics.py` (`roi_center_solar_zenith_deg > 90`, `3×3` median residual), `src/ingestion/align_goes_crossval.py` (`718` paired G16/G18 scans across 5 windows; max offset `1.7 s` in `event_1`, `3.8 s` across all windows), `data/exports/g16_g18_spatial_independence.csv` (shared ROI support `1.000`, mean spatial Jaccard `0.427–0.550`, coincident-cell fraction `0.621–0.960`), and `figures/figure_5_detector_snow_stamp.png` (clean deep-night `baseline` at `0.000 ppm` vs. a 2-pixel `+31.3σ_MAD` cluster at `2024-05-11 06:05 UTC`, `SZA = 158.2°`, `0.515 ppm`).
- **Twilight vs. deep-night diagnostic:** In `all_events_metrics.csv`, almost all `C02` `SZA > 90°` outliers occur in the twilight boundary band (`90° < SZA < 105°`); during deep astronomical night (`SZA ≥ 105°`), G16 records only `0` hits in `control_flare`, `2` in `baseline`, `9` in `event_1`, `3` in `event_2`, and `10` in `event_3` across 59 scans per window.

---

## Q2: "Why didn't the X4.5 solar flare (`control_flare`) trigger anomalies if solar flares emit intense radiation?"

**30-Second Answer:**
> "Physically, solar flare X-rays are electromagnetic photons, not penetrating particles. ABI optics, baffles, and cryostat walls present roughly 2 to 4 millimeters of aluminum-equivalent shielding. Soft X-ray photons (`XRS-B`, 0.1–0.8 nm, 1.5–12 keV) have micrometer attenuation lengths and stop at the front aperture, whereas protons need roughly 30 to 50 MeV to penetrate to the focal planes. In our May 6 `X4.5` control window, reconstructed `>10 MeV` protons stayed at the 0.78 pfu floor and deep-night G16 `C02` (`SZA ≥ 105°`) had zero candidate spikes—while 24-hour `C13` still averaged 66,237 ppm from thermal cloud texture, proving why `C13` rates alone cannot be attributed to protons."

**Technical Backup:**
- **Data:** `docs/paper_draft.md` Table 1 & `docs/methods.md` Section 2.1: `control_flare` (`2024-05-05T18:00Z`–`05-06T18:00Z`) hits `XRS-B = 4.46 × 10⁻⁴ W m⁻²` (`X4.5`) near `06:35 UTC` while reconstructed `>10 MeV` protons stay at `0.78 pfu` (comparable to `baseline` at `0.89 pfu`), compared to `event_1` (`324.0 pfu >10 MeV`, `6.65 pfu >100 MeV`) and `event_3` (`942.4 pfu >10 MeV`, `13.85 pfu >100 MeV`).
- **C13 nuance:** `control_flare` G16 `C13` mean (`66,237 ppm`) exceeded `baseline` (`60,474 ppm`) and `event_2` (`43,657 ppm`), though `event_3` was highest (`81,984 ppm` G16 / `83,640 ppm` G18).

---

## Q3: "Isn't a 10-minute time series heavily autocorrelated, inflating Pearson correlation p-values?"

**30-Second Answer:**
> "Yes—both solar proton ramps and 10-minute cloud fields have strong serial autocorrelation, so naive i.i.d. Pearson *p*-values would overstate significance. Instead, `stats.py` computes moving-block bootstrap 95% confidence intervals (60-minute blocks, 500 resamples), evaluates zero-lag correlations against 500 circular time-shift permutations that preserve serial structure, and applies Benjamini–Hochberg FDR (`fdr_q_value`) across all 80 event–satellite–band–predictor tests. Across all 80 tests, the smallest nominal zero-lag *p*-value is 0.0359 and the smallest FDR *q*-value is 0.5456—none passes multiplicity correction, so we report all correlations strictly as descriptive."

**Technical Backup:**
- **Code/Data:** `src/analysis/stats.py` (`block_bootstrap_ci`, `circular_shift_permutation_test`, `compute_lag_crosscorr`, `benjamini_hochberg_qvalues`) and `data/exports/stats_summary.csv` (80 rows, seed = `42`, `block_size_scans = 6`, `n_resamples = 500`, `n_permutations = 500`, Bonferroni threshold `0.05/80 = 0.000625`).
- **Honest methodological caveats:** Circular-shift *p*-values test zero lag only (not the selected lag peak), 26 of 80 selected peaks hit the `±180 min` search boundary, and row-index offsets cross the 730-min daylight gap in `event_2` `C02` and two 20-min missing-scan gaps in `event_3` `C13`.

---

## Q4: "Why use GOES-16 vs. GOES-18 instead of Meteosat/SEVIRI?"

**30-Second Answer:**
> "We built a full EUMETSAT OAuth2 client and `satpy` HRSEVIRI diagnostic (`eumetsat_client.py`), queried `EO:EUM:DAT:MSG:HRSEVIRI`, and hit an upstream HTTP 403 archive-licensing restriction on retrieval. Following our pre-planned Trigger C fallback, we pivoted to public anonymous NOAA S3 access for GOES-16 (75.2°W) and GOES-18 (137.0°W). That gave us 718 synchronized dual-satellite scan pairs across all five windows (max timing offset 1.7 s in `event_1`, 3.8 s overall) with identical ABI instruments viewing our 105°W Pacific box symmetrically at roughly 34° viewing zenith angle (sec θ_v ≈ 1.21)."

**Technical Backup:**
- **Code/Data:** `src/ingestion/eumetsat_client.py`, `src/ingestion/align_goes_crossval.py`, `data/exports/all_events_g16_g18_alignment.csv`, `data/exports/g16_g18_spatial_independence.csv`, and `docs/methods.md` Section 4.
- **Bonus point:** Unlike GOES vs. Meteosat—which views different hemispheres with different sensors and local solar times—GOES-16 and GOES-18 observe the same ocean target at the exact same local midnight (`07:00 UTC`), while preserving full shared 0.05° ROI support (`1.000`) after projection-corrected cropping.

---

## Q5: "Why are `C02` and `C13` responding differently?"

**30-Second Answer:**
> "Because `C02` and `C13` are physically distinct focal-plane modules with very different spatial resolution, active detector volume, and scene background floors. `C02` (0.64 µm VNIR) is a silicon detector at 0.5 km resolution—16 times more pixels per square degree than `C13`—and drops to a clean, zero-centered dark readout floor at deep night (`σ_MAD ≈ 0.705`, baseline mean `220.5 ppm` including twilight), letting isolated spikes stand out. `C13` (10.3 µm IR) is a cryogenically cooled HgCdTe detector at 2.0 km resolution emitting thermal radiance 24 hours a day, where sharp convective cloud-top edges drive a `~60,000 ppm` local-residual background."

**Technical Backup:**
- **Numbers:** Full-disk grids are `21696 × 21696` (`C02`) vs. `5424 × 5424` (`C13`), normalized via `outlier_rate_ppm` (`16×` pixel-density ratio preserved at native resolution). Empirical baseline recovery (`data/exports/empirical_spike_recovery.csv`): at `+8σ`, single-pixel / `2×2` recovery is `100% / 100%` for `C02` and `95.0% / 87.3%` for `C13`.
- **Detector physics:** Differences in pixel pitch, active depletion depth, readout despiking, and scene contrast mean local-median anomalies behave very differently in Si VNIR vs. cooled HgCdTe IR arrays.

---

## Q6: "What is the practical value for weather forecasting?"

**30-Second Answer:**
> "Our pipeline outlines two zero-hardware operational concepts for NOAA/NESDIS and EUMETSAT once validated against independent strike labels. First, running the fast 3×3 MAD and streak filter on deep-night `C02` streams could turn operational imagers into passive 'secondary dosimeters' monitoring focal-plane transients inside the optical cryostat at geostationary orbit with zero added mass, power, or downlink cost. Second, it offers an automated Level-1b/Level-2 pre-filter candidate to flag transient spikes upstream of cloud masks, nighttime SST inversions, and NWP assimilation during severe radiation storms—though our current data are descriptive and require labeled calibration before operational deployment."

**Technical Backup:**
- **Operational readiness boundary:** Uses only standard `ABI-L1b-RadF` `Rad` and `DQF` fields (`src/analysis/metrics.py` + `src/visualization/make_snow_stamp.py`) and is verified by 43+ automated tests, with next steps clearly scoped to gap-aware UTC lag permutations, formal event-vs-control tests, and independent particle-hit ground truth.

---

## Q7: "Isn't a null result just a failed experiment?"

**30-Second Answer:**
> "No—it's a bounded null, not a miss. Figure 1's empirical recovery curves inject synthetic spikes into real baseline scans and show the pipeline detects pixel-level hits at high efficiency once they clear roughly `+8σ`: `100%` for single-pixel and `2×2` `C02`, `95.0%` and `87.3%` for `C13`. So we didn't fail to look—we established what we could have seen and then didn't. The result sets a quantified ceiling on any operational-product particle signature over these windows, which is an informative measurement, not an empty search."

**Technical Backup:**
- **Bounded vs. weak distinction:** A weak experiment has unknown sensitivity; here sensitivity is measured. `data/exports/empirical_spike_recovery.csv` (recovery vs. injected amplitude, with Wilson CIs): at `+8σ`, single-pixel / `2×2` recovery is `100% / 100%` (`C02`, `1728` trials/cell) and `95.0% / 87.3%` (`C13`, `3456` trials/cell); below `~+6σ` efficiency falls off steeply (e.g. `C02` single-pixel `84.5%` at `+6σ`, `42.2%` at `+5σ`), which bounds where the method is blind.
- **What the null bounds:** The absence of an FDR-significant proton association (`stats_summary.csv`: smallest zero-lag `p = 0.0359`, smallest `q = 0.5456` across 80 tests) is a statement about `≥+8σ`, `DQF == 0` candidate anomalies in the operational product—not a claim that no particles struck the detector.
- **Guardrail:** Recovery curves use injected synthetic spikes on real scenes; they characterize detectability, not real particle-hit recall, which remains unmeasured without independent strike labels.

---

## Q8: "Why should we trust an n=3-event study?"

**30-Second Answer:**
> "We don't oversell it—this is a feasibility pilot, not a population study. We analyze five 24-hour windows in a deliberate three-vs-two design: three May–June 2024 storm periods against two non-storm controls—one `X4.5` flare with no proton event and one quiet baseline—all over the same fixed equatorial-Pacific box. That design is powered to demonstrate the method end-to-end and to separate storm from non-storm behavior qualitatively. It cannot estimate an event-rate distribution or a dose-response curve; those need many more events and independent labels, which we scope as next steps."

**Technical Backup:**
- **What the design supports:** method validation end-to-end (ingestion → detection → dual-satellite overlap audit → autocorrelation-aware inference), plus a controlled contrast—3 storm windows vs. `control_flare` (X-ray-only, protons at the `0.78 pfu` floor) vs. `baseline` (quiet, `0.89 pfu`)—so a proton-driven signal would have a place to appear.
- **What it cannot support:** no event-rate or occurrence-frequency estimate, no calibrated dose-response, and no cross-site generalization; with 5 windows the `80`-test family is multiplicity-limited (`stats_summary.csv`, Bonferroni threshold `0.05/80 = 0.000625`).
- **Guardrail:** conclusions are descriptive and window-specific; the five windows are a pilot sample, not a representative draw from all storms.

---

## Q9: "If the quality flags remove the real hits, didn't you test the wrong thing?"

**30-Second Answer:**
> "We tested exactly the product the question is about. `DQF == 0` is the calibrated, operational Level-1b radiance that NOAA/NESDIS and downstream users actually ingest for cloud masks, SST, and NWP assimilation. Our null is a statement about that operational product: over these windows, `≥+8σ` candidate anomalies in `DQF == 0` pixels show no FDR-significant proton association. That's the right target for an operational-impact question. Whether particles perturbed pixels that the quality flags later masked is a different, physics-level question we explicitly don't claim to answer."

**Technical Backup:**
- **Why the operational product is the intended target:** `DQF == 0` is what reaches forecasters and assimilation systems; a signal there is what would matter operationally. `src/analysis/metrics.py` restricts detection to `DQF == 0` pixels (`<25` eligible → `NaN` rate), with non-`DQF == 0` pixels filled by the `DQF == 0` median before filtering.
- **Scope boundary, not a blind spot:** the pipeline measures candidate anomalies that survive operational quality control; it does not and cannot recover hits that upstream flags removed, because the dataset has no independent particle-strike labels (no missed-hit recall).
- **Guardrail:** the null concerns the operational product, not the underlying detector physics; we do not claim particles failed to strike the focal plane.

---

## Q10: "Did you actually show anything positive?"

**30-Second Answer:**
> "Yes—a methods result. We show the detector responds to real scene variability: `C13` tracks convective cloud-edge texture 24 hours a day, and injected spikes are recovered on real scenes per Figure 1. More importantly, our two-satellite overlap audit and storm-vs-control ordering correctly attribute that coincidence to shared geography and weather, not space weather—the simultaneity excess is as large in the quiet baseline as in storms. That design actively prevents a naive false-positive 'we detected proton hits' conclusion, which is the contribution a careful sensitivity study should make."

**Technical Backup:**
- **Positive detection of real scene structure:** `C13` 24-hour thermal cloud-edge background (`~60,000 ppm` local-residual scale; `baseline` G16 mean `60,474 ppm`) and the empirical recovery curves (`empirical_spike_recovery.csv`) confirm the method detects genuine injected spikes on real scenes.
- **Discriminators that prevent a false positive:** the G16/G18 geographic overlap audit (`g16_g18_spatial_independence.csv`, mean Jaccard `0.427–0.550`, coincident-cell fraction `0.621–0.960`) plus the storm-vs-control-vs-baseline contrast (`stats_summary.csv`, no FDR-significant proton association; smallest `q = 0.5456`) separate shared-scene coincidence from the space-weather hypothesis. The quiet-baseline-equals-storm simultaneity excess comes from the time-mismatch null (supplementary analysis in `g16_g18_time_mismatch_null.csv`; not in the tracked baseline exports or paper tables).
- **Guardrail:** "method detects scene variability and correctly rejects a naive proton attribution" is a methods contribution; these remain candidate anomalies with no confirmed particle strikes and no proton-flux causation claim.
