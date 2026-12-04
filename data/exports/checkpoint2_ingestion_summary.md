# Checkpoint 2 Ingestion Summary

## Multi-event GOES ingestion audit

| Event | UTC window | Expected / band | G16 C13 / C02 | G16 missing C13 / C02 | G18 C13 / C02 | G18 missing C13 / C02 | Processed footprint | Status |
|---|---|---:|---:|---:|---:|---:|---:|---|
| event_1 | 2024-05-10 18:00:00 UTC – 2024-05-11 18:00:00 UTC | 144 | 144 / 144 | 0 / 0 | 144 / 144 | 0 / 0 | 1.84 GiB | complete |
| event_2 | 2024-05-14 12:00:00 UTC – 2024-05-15 12:00:00 UTC | 144 | 144 / 144 | 0 / 0 | not requested | — | 1.01 GiB | complete |
| event_3 | 2024-06-08 00:00:00 UTC – 2024-06-09 00:00:00 UTC | 144 | 142 / 144 | 2 / 0 | not requested | — | 1022.05 MiB | incomplete |
| baseline | 2024-05-01 18:00:00 UTC – 2024-05-02 18:00:00 UTC | 144 | 144 / 144 | 0 / 0 | not requested | — | 1.03 GiB | complete |

## Missing cadence timestamps

- **event_3 G16 C13**: 2024-06-08T05:10:00Z, 2024-06-08T09:10:00Z

## Trigger C pivot for Checkpoint 2

EUMETSAT `EO:EUM:DAT:MSG:HRSEVIRI` access was blocked by the GeneralLicense/NRTLicense HTTP 403 response. Per Trigger C, the project stopped EUMETSAT API ingestion and pivoted cross-validation to GOES-16 (75.2°W) versus GOES-18 (137.0°W). The historical event_1 comparison used the equatorial Pacific ROI `[-5°, 5°] × [-95°, -85°]`; it produced 144/144 aligned pairs with a maximum absolute scan-time offset of 1.7s (within the reported ≤1.7s).

The current `config/config.yaml` ROI is [-5.0, 5.0]° latitude × [-110.0, -100.0]° longitude. This is the configured region used for any newly ingested event windows; the historical Trigger C result above describes the existing event_1 alignment manifest.

## Storage and temporary-file audit

- Total `data/processed/` footprint: 4.87 GiB (5,234,185,225 bytes).
- `.nc` files remaining directly in `data/raw_tmp/`: **0**.
- G18 ingestion included in this run: **no (existing data audited where present)**.

The machine-readable per-event/satellite counts and missing cadence timestamps are in `ingestion_audit.csv`.
