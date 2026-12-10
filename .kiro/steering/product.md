# Product & Research Context: Dr. Equator (ROSPIN)

## Research Goal
**Dr. Equator** measures how frequently unusually bright local radiance outliers ("detector snow") appear in operational, calibrated GOES-16 and GOES-18 ABI Level-1b imagery (`DQF == 0`) during the May–June 2024 solar storms (`event_1`, `event_2`, `event_3`), compared against a non-SPE `X4.5` solar flare control (`control_flare`) and a quiet `baseline`, alongside GOES-16 `XRS-B` X-ray and `SGPS` energetic proton records (`>10`, `>50`, `>100` MeV reconstructed).

## Scientific Scope & Non-Overclaiming Guardrails
- **Candidate anomalies, not confirmed strikes:** Positive residuals (`>5 sigma_MAD` over a `3x3` local median on `DQF == 0` pixels) are image-structure candidates; the dataset has no independent particle-strike labels and cannot measure missed-hit recall.
- **Channel differences:** `C02` (`0.64 um`, `0.5 km` VNIR) is gated to ROI-center `SZA > 90 deg`; `C13` (`10.3 um`, `2.0 km` IR) is analyzed 24h. `rad_std` is retained only as a diagnostic, not a day/night classifier.
- **Dual-satellite overlap caveat:** GOES-16 and GOES-18 share `1.000` of the `0.05 deg` ROI support across 718 paired scans, with high temporal correlation (`0.873–0.999`) and substantial geographic outlier-mask overlap (mean Jaccard `0.427–0.550`). Shared cloud/surface structure remains a primary contributor; overlap does not prove independent particle hits.
- **Space-weather & statistical limits:** Reconstructed `>10/>50/>100 MeV` proton fluxes come from differential channels plus the measured P11 `>500 MeV` (`AvgIntProtonFlux`) channel (`AvgIntProtonFlux` is not an official `>=10 MeV` integral channel). Existing 80 zero-lag circular-shift tests show no FDR-significant associations (`min p = 0.0359`, `min q = 0.5456`).

## Current Priorities
1. **Primary:** Methodological improvements and statistical rigor—gap-aware UTC lag permutations, repeating lag selection inside permutations if testing peak lags, formal event-vs-control comparisons, and stronger validation (per `docs/paper_draft.md`).
2. **Secondary:** Targeted code cleanup (fixing the symlink path bug in `scripts/run_batch_audit.py` / `tests/test_crossval_audit.py` and deduplicating shared helpers) without breaking reproducibility, followed by paper/deck polish (`docs/`).
3. **Out of scope unless requested:** EUMETSAT/SEVIRI work (`src/ingestion/eumetsat_client.py` hit HTTP 403 and triggered the Trigger C pivot to GOES-16/GOES-18).

## Protected Baselines & Frozen Files
- **Protected baselines (do not modify or regenerate unless explicitly asked):**
  - `config/config.yaml` (locked `[-5, 5] x [-110, -100]` ROI and 5 event windows)
  - `data/exports/` (2,878 scan metrics, 80 stats rows, alignment & audit CSVs)
  - `figures/*.png` (`figure_1` through `figure_5`)
  - `docs/paper_draft.md`
- **Frozen optional diagnostic:** Keep `src/ingestion/eumetsat_client.py` intact; do not delete or refactor it unless asked.
- **Archival exploration:** `notebooks/01_explore_goes_scan.ipynb` is exploratory only; put all new reproducible logic in `src/` and `scripts/`.
