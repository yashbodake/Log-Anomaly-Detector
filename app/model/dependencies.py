from app.model import scorer, store

def get_model():
    """FastAPI DI dependency to obtain model singleton."""
    return scorer.model_artifact

def get_store():
    """FastAPI DI dependency to obtain alert store."""
    return store.alert_store
