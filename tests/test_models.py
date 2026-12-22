import numpy as np
import pandas as pd
import pytest

from fp.ml.models import (
    LightGBMOutcomeModel,
    PoissonOutcomeModel,
    feature_columns,
    outcome_probs_from_goals,
)


def test_poisson_probabilities_sum_to_one_and_are_sensible():
    p = outcome_probs_from_goals(np.array([2.5, 1.0]), np.array([0.5, 1.0]))
    assert np.allclose(p.sum(axis=1), 1.0)
    assert p[0, 0] > 0.7  # strong home favourite
    assert p[1, 0] == pytest.approx(p[1, 2])  # symmetric match


@pytest.fixture
def toy_data():
    rng = np.random.default_rng(0)
    n = 600
    diff = rng.normal(0, 1, n)
    hg = rng.poisson(np.exp(0.3 + 0.4 * diff))
    ag = rng.poisson(np.exp(0.0 - 0.4 * diff))
    return pd.DataFrame(
        {
            "f_elo_diff": diff,
            "f_noise": rng.normal(0, 1, n),
            "home_goals": hg,
            "away_goals": ag,
            "result": np.where(hg > ag, "H", np.where(hg < ag, "A", "D")),
            "id": range(n),
        }
    )


def test_feature_columns_selects_prefix(toy_data):
    assert feature_columns(toy_data) == ["f_elo_diff", "f_noise"]


@pytest.mark.parametrize("model_cls", [PoissonOutcomeModel, LightGBMOutcomeModel])
def test_models_output_valid_probabilities(toy_data, model_cls):
    feats = feature_columns(toy_data)
    model = model_cls().fit(toy_data, feats)
    p = model.predict_proba(toy_data)
    assert p.shape == (len(toy_data), 3)
    assert np.allclose(p.sum(axis=1), 1.0)
    # stronger home side -> higher home win probability
    strong = toy_data.assign(f_elo_diff=2.0).head(1)
    weak = toy_data.assign(f_elo_diff=-2.0).head(1)
    assert model.predict_proba(strong)[0, 0] > model.predict_proba(weak)[0, 0]
