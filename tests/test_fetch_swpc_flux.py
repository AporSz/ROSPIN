import numpy as np
import pandas as pd
import pytest
import xarray as xr

from src.ingestion.fetch_swpc_flux import (
    clean_flux,
    compare_g16_g18_sgps,
    dates_from_config,
    extract_integral_protons,
    satellite_urls,
    validate_official_integral_flux,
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


def test_official_integral_validation_records_actual_channel_metadata(tmp_path):
    archive = tmp_path / "swpc"
    archive.mkdir()
    times = pd.date_range("2024-05-01", periods=3, freq="1min")
    xr.Dataset(
        {
            "AvgIntProtonFlux": (
                ("time", "sensor_units"),
                np.array([[1.0, 1.0], [2.0, 2.0], [3.0, 3.0]]),
                {
                    "long_name": "Time-averaged proton fluxes in the P11 >500 MeV integral channel",
                    "units": "protons/(cm^2 sr s)",
                },
            )
        },
        coords={"time": times},
    ).to_netcdf(
        archive / "sci_sgps-l2-avg1m_g16_d20240501_v3-0-2.nc",
        engine="h5netcdf",
    )
    reconstructed_path = archive / "goes16_swpc_flux.parquet"
    pd.DataFrame({
        "time": times,
        "proton_gt10": [10.0, 20.0, 30.0],
    }).to_parquet(reconstructed_path, index=False)
    output = tmp_path / "validation.csv"

    summary = validate_official_integral_flux(
        reconstructed_path, archive, output
    )

    overall = summary.iloc[0]
    assert overall["official_threshold_mev"] == 500.0
    assert overall["n_matched_minutes"] == 3
    assert overall["pearson_r"] == pytest.approx(1.0)
    assert overall["fraction_gt10_at_least_official"] == 1.0
    assert output.is_file()


def test_satellite_urls_supports_g16_and_g18():
    xrs16, sgps16, tag16 = satellite_urls("g16")
    xrs18, sgps18, tag18 = satellite_urls("G18")
    assert "goes16" in xrs16 and "goes16" in sgps16 and tag16 == "g16"
    assert "goes18" in xrs18 and "goes18" in sgps18 and tag18 == "g18"
    with pytest.raises(ValueError, match="Unsupported GOES satellite"):
        satellite_urls("g19")


def test_compare_g16_g18_sgps_computes_window_peaks_and_ratios(tmp_path):
    times = pd.date_range("2024-05-11T00:00:00Z", periods=5, freq="1min")
    g16 = pd.DataFrame({
        "time": times,
        "xrsb_flux": [1e-5, 2e-5, 5e-5, 2e-5, 1e-5],
        "proton_gt10": [10.0, 20.0, 50.0, 40.0, 30.0],
        "proton_gt50": [1.0, 2.0, 5.0, 4.0, 3.0],
        "proton_gt100": [0.5, 1.0, 2.5, 2.0, 1.5],
    })
    g18 = pd.DataFrame({
        "time": times,
        "xrsb_flux": [1e-5, 2e-5, 5e-5, 2e-5, 1e-5],
        "proton_gt10": [12.0, 24.0, 60.0, 48.0, 36.0],
        "proton_gt50": [1.1, 2.2, 5.5, 4.4, 3.3],
        "proton_gt100": [0.55, 1.1, 2.75, 2.2, 1.65],
    })
    p16 = tmp_path / "goes16_swpc_flux.parquet"
    p18 = tmp_path / "goes18_swpc_flux.parquet"
    g16.to_parquet(p16, index=False)
    g18.to_parquet(p18, index=False)
    cfg = {
        "events": {
            "event_1": {
                "start": "2024-05-11T00:00:00Z",
                "end": "2024-05-11T00:05:00Z",
            }
        }
    }
    out_csv = tmp_path / "g16_vs_g18_sgps_comparison.csv"
    df = compare_g16_g18_sgps(p16, p18, cfg, out_csv)
    assert out_csv.is_file()
    row = df[(df["window"] == "event_1") & (df["channel"] == "proton_gt10")].iloc[0]
    assert row["n_matched_minutes"] == 5
    assert row["g16_peak"] == pytest.approx(50.0)
    assert row["g18_peak"] == pytest.approx(60.0)
    assert row["g18_to_g16_peak_ratio"] == pytest.approx(1.2)
    assert row["pearson_r"] == pytest.approx(1.0)
    assert row["log10_pearson_r"] == pytest.approx(1.0)
