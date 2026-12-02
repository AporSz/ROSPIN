"""Network-free unit tests for GOES and EUMETSAT ingestion helpers."""

from datetime import datetime, timezone

import numpy as np

from src.ingestion.eumetsat_client import load_credentials
from src.ingestion.align_goes_crossval import build_alignment_rows
from src.ingestion.goes_downloader import (
    _lat_lon_to_scan_angles,
    roi_fixed_grid_bounds,
    scan_start_time,
)


def test_scan_start_time_parses_abi_fractional_tenth_second():
    key = (
        "ABI-L1b-RadF/2024/131/03/"
        "OR_ABI-L1b-RadF-M6C13_G16_s20241310300207_"
        "e20241310309526_c20241310309570.nc"
    )

    assert scan_start_time(key) == datetime(
        2024, 5, 10, 3, 0, 20, 700000, tzinfo=timezone.utc
    )


def test_fixed_grid_projection_and_roi_bounds():
    projection = {
        "perspective_point_height": 35_786_023.0,
        "semi_major_axis": 6_378_137.0,
        "semi_minor_axis": 6_356_752.31414,
        "longitude_of_projection_origin": -75.2,
    }
    roi = {
        "lat_min": -5.0,
        "lat_max": 5.0,
        "lon_min": -95.0,
        "lon_max": -85.0,
    }

    y, x = _lat_lon_to_scan_angles(
        np.array([0.0, 0.0, 5.0, -5.0]),
        np.array([-75.2, -85.0, -90.0, -90.0]),
        projection,
    )
    y_min, y_max, x_min, x_max = roi_fixed_grid_bounds(roi, projection)

    assert y[0] == 0.0
    assert x[0] == 0.0
    assert x[1] < 0.0
    assert y_min < 0.0 < y_max
    assert x_min < x_max < 0.0
    assert np.isclose(y_min, -y_max, rtol=0.01)


def test_load_credentials_prefers_dotenv_oauth_pair_and_overrides_environment(
    tmp_path, monkeypatch
):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "EUMDAC_USER=dotenv-user\n"
        "EUMDAC_PW=dotenv-password\n"
        "EUMETSAT_CONSUMER_KEY=legacy-key\n"
        "EUMETSAT_CONSUMER_SECRET=legacy-secret\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EUMDAC_USER", "shell-user")
    monkeypatch.setenv("EUMDAC_PW", "shell-password")
    monkeypatch.setenv("EUMETSAT_CONSUMER_KEY", "shell-legacy-key")
    monkeypatch.setenv("EUMETSAT_CONSUMER_SECRET", "shell-legacy-secret")

    assert load_credentials(env_file) == ("dotenv-user", "dotenv-password")
    assert load_credentials(env_file) == ("dotenv-user", "dotenv-password")


def test_crossval_manifest_pairs_nearest_scans_within_tolerance(tmp_path):
    event_root = tmp_path / "event_1"
    filenames = {
        "G16/C13": (
            "OR_ABI-L1b-RadF-M6C13_G16_s20241311800207_e20241311809526_c20241311809570.nc",
            "OR_ABI-L1b-RadF-M6C13_G16_s20241311810207_e20241311819526_c20241311819570.nc",
        ),
        "G16/C02": (
            "OR_ABI-L1b-RadF-M6C02_G16_s20241311800207_e20241311809514_c20241311809570.nc",
            "OR_ABI-L1b-RadF-M6C02_G16_s20241311810207_e20241311819514_c20241311819570.nc",
        ),
        "G18/C13": (
            "OR_ABI-L1b-RadF-M6C13_G18_s20241311800407_e20241311809526_c20241311809570.nc",
            "OR_ABI-L1b-RadF-M6C13_G18_s20241311810407_e20241311819526_c20241311819570.nc",
        ),
        "G18/C02": (
            "OR_ABI-L1b-RadF-M6C02_G18_s20241311800407_e20241311809514_c20241311809570.nc",
            "OR_ABI-L1b-RadF-M6C02_G18_s20241311810407_e20241311819514_c20241311819570.nc",
        ),
    }
    for subdir, files in filenames.items():
        directory = event_root / subdir
        directory.mkdir(parents=True)
        for filename in files:
            (directory / filename).touch()

    rows = build_alignment_rows(event_root)

    assert len(rows) == 2
    assert rows[0]["g16_c13_file"].startswith("G16/C13/")
    assert rows[0]["g18_c02_file"].startswith("G18/C02/")
    assert rows[0]["time_offset_sec"] == "20.000"
