import numpy as np
import pandas as pd
import pytest
import xarray as xr

from src.ingestion.fetch_swpc_flux import (
    clean_flux,
    dates_from_config,
    extract_integral_protons,
)


def test_dates_from_config_expands_utc_windows_and_skips_nulls():
    """Verify configured UTC intervals expand to unique sorted YYYYMMDD strings while skipping nulls."""
    cfg = {
        "events": {
            "event_1": {
                "start": "2024-05-10T18:00:00Z",
                "end": "2024-05-11T18:00:00Z",
            },
            "event_2": {
                "start": "2024-05-14T12:00:00Z",
                "end": "2024-05-15T12:00:00Z",
            },
            "event_3": {
                "start": "2024-06-08T00:00:00Z",
                "end": "2024-06-09T00:00:00Z",
            },
            "baseline": {
                "start": "2024-05-01T18:00:00Z",
                "end": "2024-05-02T18:00:00Z",
            },
            "unconfigured": {
                "start": None,
                "end": None,
            },
        }
    }

    assert dates_from_config(cfg) == [
        "20240501",
        "20240502",
        "20240510",
        "20240511",
        "20240514",
        "20240515",
        "20240608",
        "20240609",
    ]


def test_dates_from_config_rejects_inverted_window():
    """Verify end < start raises ValueError."""
    cfg = {
        "events": {
            "bad_event": {
                "start": "2024-05-12T00:00:00Z",
                "end": "2024-05-11T00:00:00Z",
            }
        }
    }
    with pytest.raises(ValueError, match="must not precede start"):
        dates_from_config(cfg)


def test_clean_flux_masks_negative_sentinels():
    """Verify negative fill values become NaN without mutating the source array."""
    raw = np.array([-9999.0, 0.0, 1.25e-5, -1.0e31], dtype=np.float32)
    cleaned = clean_flux(raw)

    assert raw[0] == -9999.0
    assert np.isnan(cleaned[0])
    assert cleaned[1] == 0.0
    assert np.isclose(cleaned[2], 1.25e-5)
    assert np.isnan(cleaned[3])


def test_extract_integral_protons_kev_and_telescope_averaging():
    """Verify each sensor's keV spectrum plus the SGPS >500 MeV integral tail."""
    times = pd.date_range("2024-05-11T06:00:00Z", periods=3, freq="1min").tz_localize(None)

    e_low = np.array([[1_000.0, 50_000.0, 200_000.0], [1_500.0, 80_000.0, 300_000.0]])
    e_high = np.array([[5_000.0, 100_000.0, 400_000.0], [6_000.0, 120_000.0, 500_000.0]])

    # Shape: (time=3, sensor=2, channel=3), units in protons/(cm^2 s sr keV).
    diff_flux = np.zeros((3, 2, 3), dtype=np.float64)
    diff_flux[0, :, :] = 0.001
    diff_flux[1, 0, :] = 0.001
    diff_flux[1, 1, :] = [-9999.0, -9999.0, -9999.0]
    diff_flux[2, :, :] = -9999.0

    # SGPS AvgIntProtonFlux is the >500 MeV channel, not >100 MeV.
    int_flux = np.array(
        [
            [4.0, 6.0],
            [2.0, -9999.0],
            [-9999.0, -9999.0],
        ],
        dtype=np.float64,
    )

    ds = xr.Dataset(
        data_vars={
            "AvgDiffProtonFlux": (
                ("time", "sensor", "diff_chan"),
                diff_flux,
                {"units": "protons/(cm^2 s sr keV)"},
            ),
            "AvgIntProtonFlux": (
                ("time", "sensor"),
                int_flux,
                {"units": "protons/(cm^2 s sr)"},
            ),
            "DiffProtonLowerEnergy": (
                ("sensor", "diff_chan"),
                e_low,
                {"units": "keV"},
            ),
            "DiffProtonUpperEnergy": (
                ("sensor", "diff_chan"),
                e_high,
                {"units": "keV"},
            ),
        },
        coords={"time": times},
    )

    df = extract_integral_protons(ds)

    # A flat 1e-3 differential spectrum integrates to the threshold interval.
    # Average the separately integrated telescope results, including the >500 MeV tail.
    assert np.isclose(df.loc[0, "proton_gt10"], 495.0)
    assert np.isclose(df.loc[0, "proton_gt50"], 455.0)
    assert np.isclose(df.loc[0, "proton_gt100"], 405.0)
    assert np.isclose(df.loc[1, "proton_gt10"], 492.0)
    assert np.isclose(df.loc[1, "proton_gt50"], 452.0)
    assert np.isclose(df.loc[1, "proton_gt100"], 402.0)
    assert np.isnan(df.loc[2, "proton_gt10"])
    assert np.isnan(df.loc[2, "proton_gt50"])
    assert np.isnan(df.loc[2, "proton_gt100"])
