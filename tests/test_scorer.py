import os
import numpy as np
import pytest
from sklearn.ensemble import IsolationForest
from app.model import scorer

@pytest.fixture(autouse=True)
def clean_model_singleton():
    """Ensure model_artifact singleton starts and ends clean for each test."""
    original = scorer.model_artifact
    scorer.model_artifact = None
    yield
    scorer.model_artifact = original

def test_load_nonexistent_model_returns_false():
    success = scorer.load_model_from_disk("nonexistent_path.joblib")
    assert success is False
    assert scorer.is_trained() is False

def test_score_entry_without_training_raises_value_error():
    features = np.zeros((1, 8))
    with pytest.raises(ValueError, match="Model has not been trained or loaded"):
        scorer.score_entry(features)

def test_scoring_and_top_features_with_mock_artifact():
    # Setup mock Isolation Forest and training parameters
    mock_model = IsolationForest(n_estimators=10, random_state=42)
    dummy_x = np.random.randn(50, 8)
    mock_model.fit(dummy_x)

    # Compute mock min/max decision scores
    scores = mock_model.decision_function(dummy_x)
    raw_min = float(np.min(scores))
    raw_max = float(np.max(scores))

    mock_means = {
        "status_code": 200.0,
        "bytes_sent": 1000.0,
        "request_time": 0.1,
        "is_error": 0.0,
        "is_server_error": 0.0,
        "path_depth": 2.0,
        "method_encoded": 0.0,
        "hour_of_day": 12.0,
    }

    mock_artifact = {
        "model": mock_model,
        "raw_min": raw_min,
        "raw_max": raw_max,
        "training_means": mock_means,
        "n_samples": 50,
        "feature_names": list(mock_means.keys()),
    }

    # Inject mock artifact into singleton
    scorer.model_artifact = mock_artifact
    assert scorer.is_trained() is True

    # Test scoring: should be between 0 and 1
    sample_feat = np.random.randn(1, 8)
    score = scorer.score_entry(sample_feat)
    assert 0.0 <= score <= 1.0

    # Test score clipping (simulate extreme raw scores)
    # Extremely anomalous point: decision_function should yield a very low score
    # We want to check that it stays within bounds [0.0, 1.0]
    # To test clip, we can mock decision_function or check extreme points
    extreme_anom_feat = np.array([[500.0, 9999999.0, 100.0, 1.0, 1.0, 10.0, 4.0, 3.0]])
    score_extreme = scorer.score_entry(extreme_anom_feat)
    assert 0.0 <= score_extreme <= 1.0

    # Test top features calculation
    # Define a custom feature set where status_code has the largest deviation
    # mock_means: "status_code": 200.0, "bytes_sent": 1000.0
    test_features = {
        "status_code": 500.0,  # dev = 300
        "bytes_sent": 1100.0,  # dev = 100
        "request_time": 0.2,   # dev = 0.1
        "is_error": 1.0,       # dev = 1.0
        "is_server_error": 1.0,# dev = 1.0
        "path_depth": 2.0,     # dev = 0.0
        "method_encoded": 0.0, # dev = 0.0
        "hour_of_day": 12.0,   # dev = 0.0
    }

    top = scorer.get_top_features(test_features, n=3)
    assert len(top) == 3
    # "status_code" deviation is 300 (largest)
    # "bytes_sent" deviation is 100 (second largest)
    assert top[0] == "status_code"
    assert top[1] == "bytes_sent"

def test_dependencies():
    from app.model.dependencies import get_model, get_store
    from app.model import store
    assert get_model() is scorer.model_artifact
    assert get_store() is store.alert_store
