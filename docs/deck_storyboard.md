# Dr. Equator speaker guide

[Manuscript and tables](paper_draft.md) · [Methods](methods.md) · [Statistical export](../data/exports/stats_summary.csv)

## Rehearsal plan

Allow 20 minutes for the talk and reserve questions for the end. The times below include explaining the figures and changing speakers. Use the notes as prompts.

| Elapsed time | Speaker | Slides | Handoff |
|---|---|---|---|
| 0:00–5:30 | Lucian | 1–3 | Ask Apor-Tamás why the May storm covers a different region. |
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

### 4. Event 1 covered a different part of the Pacific

**Apor-Tamás · 2 min**

Our first idea was to measure deep space. The sampled off-disk corner contained fill values, so we used two equatorial Pacific areas. Both extend from 5° S to 5° N. The May 10–11 files cover a region 15 degrees farther east. Both satellites observed that region, so their simultaneous comparison is useful. Across dates, however, different weather and viewing geometry can change the result. For a like-for-like comparison we need to crop Event 1 again. Claudiu will show how we count candidate pixels.

Evidence — data/exports/ingestion_audit.csv and docs/methods.md.

### 5. How we count unusual pixels

**Claudiu · 2 min**

We analyze each channel on its native grid. After excluding fill and flagged pixels, we subtract a three-by-three local median and compare each positive residual with a robust scan-wide scale. We count outliers per million eligible pixels. The right panel shows twenty trials per amplitude against a fixed threshold in Gaussian noise. The production detector estimates its scale from the scene. The unit tests count all detections, so they cannot establish location-matched recall or detector efficiency in flight.

[Figure 1](../figures/figure_1_method_and_injection.png) · Evidence — src/analysis/metrics.py, tests/test_metrics.py and Figure 1.

### 6. Event 1 on May 10–11, 2024

**Claudiu · 2 min 30 s**

Read all three panels on the same UTC axis. The X-ray maximum came at 01:23 UTC on May 11. The estimated flux above 100 MeV peaked at 07:06. The infrared series varies substantially within the day. The visible trace covers only local night, and a blank part of that trace means we excluded daylight. The upper and lower axes use log scales. The timing gives us a question to test, but the shapes alone cannot identify particle hits. Now compare those rates with the two controls.

[Figure 2](../figures/figure_2_event1_timeseries.png) · Evidence — Figure 2, Table 1 and the May 10–11 NOAA GOES-16 XRS and SGPS archives.

### 7. The flare control had the highest infrared mean

**Claudiu · 2 min**

The flare control has the highest GOES-16 infrared mean, about 88,581 outliers per million eligible pixels. Event 3, with the largest reconstructed proton peak, has about 80,880. This ordering challenges a simple reading of the metric as a proton counter. The whiskers describe uncertainty in individual means. We would need a separate estimate of each difference to test a storm effect. The orange point also covers another region. Apor will now compare the satellites within that region.

[Figure 3](../figures/figure_3_event_comparison.png) · Evidence — Figure 3 and data/exports/stats_summary.csv, G16 C13 rows.

### 8. Two satellites observed Event 1 just seconds apart

**Apor-Tamás · 2 min 30 s**

The left panel pairs the two satellites by time. A maximum manifest offset of 1.7 seconds says how closely the scans align. It tells us nothing about agreement in the values. The right panel shows the signed correlation at the largest absolute correlation for each predictor. Two searches reached the boundary at minus 180 minutes. The permutation code tests zero lag. It supplies no significance test for the selected peaks. A corrected analysis should repeat the full lag search for every shift and preserve missing timestamps.

[Figure 4](../figures/figure_4_cross_validation_and_lags.png) · Evidence — Figure 4, data/exports/event_1_g16_g18_alignment.csv and src/analysis/stats.py.

### 9. What limits the interpretation?

**Apor-Tamás and Lucian · 2 min**

Apor: Event 1 is the only window with both satellites. Two June 8 infrared observations were unavailable at 05:10 and 09:10 UTC. The visible series for Event 2 includes a 730-minute gap across the day. Row offsets treat both kinds of gaps as adjacent samples. Lucian: In the synthetic tests the count passes the specified thresholds, but counts alone cannot tell us which sites were recovered. We cannot estimate missed particle hits or make recommendations about downstream weather products. Independent labels and matched regions would make a stronger test.

Evidence — data/exports/all_events_metrics.csv, tests/test_metrics.py and docs/methods.md.

### 10. What the bright pixels tell us

**Lucian · 1 min 30 s**

Return to the bright pixel we started with. We can say how unusual it is within its neighborhood. We cannot yet tell a user what caused it. The clearest check is the flare control, which has the highest mean infrared outlier rate despite its low reconstructed proton peak. The next run should use one region, preserve real time gaps and repeat the lag search inside each permutation. For reproduction, start with the README and the archived scan metrics. Invite questions about the controls, timing or detector validation.

Evidence — README.md and docs/paper_draft.md, sections 4–5.

## Questions to rehearse

**Does a high outlier rate mean the satellite missed thousands of proton hits?**

No. The metric counts local radiance differences among pixels with quality flag zero. Cloud edges, texture and changes in the estimated noise scale can all contribute. An independent label for each strike would be needed to estimate missed hits.

**Why is the flare control useful?**

Its X4.5 flare coincided with a low reconstructed >10 MeV peak of 0.78 pfu. Its infrared mean was the largest of the five windows. That weakens a simple proton-count interpretation, but a single control day cannot establish a mechanism.

**What does the p-value of 0.041916 mean?**

It describes the zero-lag test for Event 1 GOES-18 C02 and estimated >10 MeV flux. The correlation of 0.793 at +110 minutes comes from a separate search. With 72 complete observations, only 61 pairs overlap at that offset. The smallest zero-lag p-value exceeds 0.05/48. We have no corrected significance estimate for the selected peak.

**Why did the two satellites need different regions?**

Both satellites used the same region for Event 1. The difference is across dates. Event 1 used a historical crop centred at 90°W. The other dates used 105°W. Reprocessing both Event 1 platforms at 105°W would remove that mismatch.

**Why do two missing scans matter?**

A row shift of one usually means ten minutes. Across the two June gaps it means twenty minutes. The nighttime filter introduces a much longer break in Event 2. A corrected analysis needs a regular time grid with masked gaps.

**Did the synthetic test show 96% recovery?**

The visible test requires at least 48 total detections after 50 injections. A false positive elsewhere can offset a missed injection. Match detections to their injected coordinates before quoting recall.

**Can another group reproduce the figures?**

The repository includes the scan metrics and summary CSV files. Follow the [README](../README.md) to retrieve the space-weather archive and regenerate the figures. For the historical Event 1 result use the stored metrics. A fresh download under the current configuration targets a different region.
