import pandas as pd
import pytest

from src.visualization.make_figures import _event_flux


def test_event_flux_uses_only_observed_cadence_bins():
    start = pd.Timestamp("2024-05-10T18:00Z")
    event = pd.DataFrame({"time": start + pd.to_timedelta([5, 1435], unit="min")})
    flux = pd.DataFrame({"time": start + pd.to_timedelta([1440, 1439, 0, -1], unit="min")})
    result = _event_flux(event, flux)
    assert result.time.tolist() == [start, start + pd.Timedelta(minutes=1439)]
    with pytest.raises(ValueError, match="overlap"):
        _event_flux(event, flux.iloc[:1])
