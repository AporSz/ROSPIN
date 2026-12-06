# Checkpoint 2 Ingestion Summary

## Multi-event GOES ingestion audit

| Event | UTC window | Expected / band | G16 C13 / C02 | G16 missing C13 / C02 | G18 C13 / C02 | G18 missing C13 / C02 | Processed footprint | Status |
|---|---|---:|---:|---:|---:|---:|---:|---|
| event_1 | 2024-05-10 18:00:00 UTC – 2024-05-11 18:00:00 UTC | 144 | 144 / 144 | 0 / 0 | 144 / 144 | 0 / 0 | 1.84 GiB | complete |
| event_2 | 2024-05-14 12:00:00 UTC – 2024-05-15 12:00:00 UTC | 144 | 144 / 144 | 0 / 0 | not requested | — | 1.01 GiB | complete |
| event_3 | 2024-06-08 00:00:00 UTC – 2024-06-09 00:00:00 UTC | 144 | 142 / 144 | 2 / 0 | not requested | — | 1022.05 MiB | incomplete |
| control_flare | 2024-05-05 18:00:00 UTC – 2024-05-06 18:00:00 UTC | 144 | 144 / 144 | 0 / 0 | not requested | — | 1.07 GiB | complete |
| baseline | 2024-05-01 18:00:00 UTC – 2024-05-02 18:00:00 UTC | 144 | 144 / 144 | 0 / 0 | not requested | — | 1.03 GiB | complete |

## Missing cadence timestamps

- **event_3 G16 C13**: 2024-06-08T05:10:00Z, 2024-06-08T09:10:00Z

## Trigger C pivot for Checkpoint 2

EUMETSAT `EO:EUM:DAT:MSG:HRSEVIRI` access was blocked by the GeneralLicense/NRTLicense HTTP 403 response. Per Trigger C, the project stopped EUMETSAT API ingestion and pivoted cross-validation to GOES-16 versus GOES-18. The event_1 manifest contains 144/144 aligned pairs with a maximum absolute scan-time offset of 1.7s.

The configured ROI is [-5.0, 5.0]° latitude × [-110.0, -100.0]° longitude. Each event's stored ROI and whether its band products agree with the configuration are recorded in `ingestion_audit.csv`; historical products are not silently treated as matching the configured ROI.

## Storage and temporary-file audit

- Total `data/processed/` footprint: 5.94 GiB (6,383,131,480 bytes).
- `.nc` files remaining directly in `data/raw_tmp/`: **0**.
- G18 ingestion included in this run: **no (existing data audited where present)**.

The machine-readable per-event/satellite counts and missing cadence timestamps are in `ingestion_audit.csv`.
