import numpy as np
import pytest

from fp.ml.metrics import accuracy, brier, implied_probabilities, log_loss, rps


def test_perfect_prediction_scores_zero():
    y = ["H", "D", "A"]
    p = np.eye(3)
    assert rps(y, p) == pytest.approx(0.0)
    assert brier(y, p) == pytest.approx(0.0)
    assert accuracy(y, p) == 1.0
    assert log_loss(y, p) == pytest.approx(0.0, abs=1e-9)


def test_rps_penalises_distance():
    # Predicting a draw is "closer" to a home win than predicting an away win
    near = rps(["H"], [[0.0, 1.0, 0.0]])
    far = rps(["H"], [[0.0, 0.0, 1.0]])
    assert near < far
    assert far == pytest.approx(1.0)


def test_uniform_log_loss():
    assert log_loss(["H"], [[1 / 3, 1 / 3, 1 / 3]]) == pytest.approx(np.log(3))


def test_implied_probabilities_remove_margin():
    p = implied_probabilities([2.0], [3.4], [3.8])
    assert p.sum() == pytest.approx(1.0)
    assert p[0, 0] > p[0, 2]
