import os
import logging
from datetime import datetime, timezone
import joblib
import numpy as np
from sklearn.ensemble import IsolationForest
from app.ingest.features import FEATURE_NAMES

logger = logging.getLogger(__name__)

def train_model(
    feature_matrix: np.ndarray,
    model_path: str,
    n_estimators: int = 100,
    contamination: float = 0.05,
) -> dict:
    """Train Isolation Forest model on the provided baseline feature matrix and save it to disk.

    Args:
        feature_matrix: Shape (N, 8) numpy array of baseline features.
        model_path: The file path to save the trained model artifact.
        n_estimators: The number of trees in the Isolation Forest.
        contamination: The expected proportion of outliers in the data.

    Returns:
        dict: The trained model artifact dictionary.
    """
    logger.info(
        f"Starting model training with {len(feature_matrix)} samples, "
        f"n_estimators={n_estimators}, contamination={contamination}"
    )

    # Instantiate and fit Isolation Forest
    model = IsolationForest(
        n_estimators=n_estimators,
        contamination=contamination,
        random_state=42,
    )
    model.fit(feature_matrix)

    # Compute raw scores on training data to get min/max for normalization
    raw_scores = model.decision_function(feature_matrix)
    raw_min = float(np.min(raw_scores))
    raw_max = float(np.max(raw_scores))

    # Compute training feature means
    feature_means_arr = np.mean(feature_matrix, axis=0)
    training_means = {
        name: float(feature_means_arr[i])
        for i, name in enumerate(FEATURE_NAMES)
    }

    # Construct the artifact structure
    artifact = {
        "model": model,
        "raw_min": raw_min,
        "raw_max": raw_max,
        "training_means": training_means,
        "trained_at": datetime.now(timezone.utc),
        "n_samples": int(len(feature_matrix)),
        "feature_names": list(FEATURE_NAMES),
    }

    # Save to disk
    dir_name = os.path.dirname(model_path)
    if dir_name:
        os.makedirs(dir_name, exist_ok=True)
    
    joblib.dump(artifact, model_path)
    logger.info(f"Model artifact successfully saved to {model_path}")

    return artifact
