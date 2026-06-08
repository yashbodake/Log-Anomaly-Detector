import os
import joblib
import numpy as np
import pytest
from app.model.trainer import train_model

def test_train_model_saves_and_returns_correct_dict(tmp_path):
    # Create random features of shape (60, 8)
    np.random.seed(42)
    feature_matrix = np.random.randn(60, 8)
    model_path = str(tmp_path / "model.joblib")

    # Train model
    artifact = train_model(
        feature_matrix=feature_matrix,
        model_path=model_path,
        n_estimators=50,
        contamination=0.1,
    )

    # Assert correct structure in returned dictionary
    assert "model" in artifact
    assert "raw_min" in artifact
    assert "raw_max" in artifact
    assert "training_means" in artifact
    assert "trained_at" in artifact
    assert artifact["n_samples"] == 60
    assert len(artifact["feature_names"]) == 8

    # Verify model file was saved to disk and can be loaded
    assert os.path.exists(model_path)
    loaded = joblib.load(model_path)
    assert loaded["n_samples"] == 60
    assert np.isclose(loaded["raw_min"], artifact["raw_min"])
    assert np.isclose(loaded["raw_max"], artifact["raw_max"])
    assert loaded["training_means"] == artifact["training_means"]
