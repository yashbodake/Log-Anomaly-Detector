import os
import logging
import joblib
import numpy as np

logger = logging.getLogger(__name__)

# Module-level singleton placeholder
model_artifact: dict | None = None

def load_model_from_disk(path: str) -> bool:
    """Load model artifact from disk using joblib.

    Args:
        path: Path to the serialized model artifact file.

    Returns:
        bool: True if loaded successfully, False otherwise.
    """
    global model_artifact
    if not os.path.exists(path):
        logger.warning(f"No pre-trained model found at {path}")
        model_artifact = None
        return False

    try:
        loaded = joblib.load(path)
        if isinstance(loaded, dict) and "model" in loaded:
            model_artifact = loaded
            logger.info(f"Model artifact successfully loaded from {path}")
            return True
        else:
            logger.error(f"Invalid model artifact structure in {path}")
            model_artifact = None
            return False
    except Exception as e:
        logger.error(f"Error loading model from {path}: {e}")
        model_artifact = None
        return False

def is_trained() -> bool:
    """Check if the model is currently trained and loaded.

    Returns:
        bool: True if model is trained and loaded, False otherwise.
    """
    return model_artifact is not None

def score_entry(features: np.ndarray) -> float:
    """Score a feature vector against the Isolation Forest model.

    Args:
        features: NumPy array of shape (1, 8) or (8,).

    Returns:
        float: Normalised anomaly score in range [0, 1].
    """
    if model_artifact is None:
        raise ValueError("Model has not been trained or loaded.")

    model = model_artifact["model"]
    raw_min = model_artifact["raw_min"]
    raw_max = model_artifact["raw_max"]

    # Ensure shape is 2D (1, 8)
    if features.ndim == 1:
        features = features.reshape(1, -1)

    raw_score = float(model.decision_function(features)[0])

    if raw_max == raw_min:
        score = 0.0
    else:
        score = 1.0 - (raw_score - raw_min) / (raw_max - raw_min)

    return float(np.clip(score, 0.0, 1.0))

def get_top_features(features: dict, n: int = 3) -> list[str]:
    """Identify the top n features contributing to the anomaly.

    Calculates the absolute deviation of each feature from its baseline mean.

    Args:
        features: Dictionary mapping feature name to its float value.
        n: Number of top features to return.

    Returns:
        list[str]: Up to n feature names sorted by descending deviation.
    """
    if model_artifact is None:
        return []

    training_means = model_artifact["training_means"]
    deviations = {
        name: abs(features.get(name, 0.0) - training_means.get(name, 0.0))
        for name in training_means
    }

    return sorted(deviations, key=deviations.get, reverse=True)[:n]
