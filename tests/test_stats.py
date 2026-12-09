import numpy as np
import pytest

from src.analysis.stats import (
    benjamini_hochberg_qvalues,
    block_bootstrap_ci,
    circular_shift_permutation_test,
    compute_lag_crosscorr,
)


def test_benjamini_hochberg_qvalues_are_rank_correct_and_preserve_missing():
    p_values = np.array([0.01, 0.04, 0.03, np.nan, 0.002])
    q_values = benjamini_hochberg_qvalues(p_values)

    assert np.allclose(q_values[[0, 1, 2, 4]], [0.02, 0.04, 0.04, 0.008])
    assert np.isnan(q_values[3])


def test_benjamini_hochberg_validates_probability_inputs():
    with pytest.raises(ValueError, match="between zero and one"):
        benjamini_hochberg_qvalues([0.2, 1.1])


def test_lag_crosscorr_recovers_predictor_leading_response():
    predictor = np.sin(np.arange(100) / 7)
    response = np.roll(predictor, 4)
    lags, correlations = compute_lag_crosscorr(response, predictor, max_lag=8)
    assert lags[np.nanargmax(correlations)] == 4
    assert correlations[np.nanargmax(correlations)] > 0.99


def test_lag_crosscorr_uses_finite_pairs_and_validates_shape():
    response = np.array([0, 1, 2, np.nan, 4, 5], dtype=float)
    predictor = np.array([0, 1, 2, 3, 4, 5], dtype=float)
    lags, correlations = compute_lag_crosscorr(response, predictor, max_lag=1)
    assert len(lags) == len(correlations) == 3
    with pytest.raises(ValueError, match="equal-length"):
        compute_lag_crosscorr([1, 2], [1], max_lag=0)


def test_block_bootstrap_ci_is_seeded_and_finite_pairwise():
    values = np.array([1, 2, 3, np.nan, 4, 5, 6], dtype=float)
    first = block_bootstrap_ci(values, block_size=2, n_resamples=100, random_state=5)
    second = block_bootstrap_ci(values, block_size=2, n_resamples=100, random_state=5)
    assert first == second
    assert first[0] < first[1]


def test_circular_shift_permutation_is_seeded_and_masks_missing_pairs():
    reference = np.sin(np.arange(60) / 5)
    signal = reference.copy()
    signal[4] = np.nan
    reference[10] = np.nan
    first = circular_shift_permutation_test(
        signal, reference, n_permutations=100, random_state=17
    )
    second = circular_shift_permutation_test(
        signal, reference, n_permutations=100, random_state=17
    )
    assert first == second
    assert first["n"] == 58
    assert first["p_value"] <= 0.1
