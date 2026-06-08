import numpy as np
from app.ingest.parser import RawLogEntry

# Fixed feature names contract matching DATA_MODEL.md
FEATURE_NAMES = [
    "status_code",
    "bytes_sent",
    "request_time",
    "is_error",
    "is_server_error",
    "path_depth",
    "method_encoded",
    "hour_of_day",
]

def extract_features(entry: RawLogEntry) -> np.ndarray:
    """Convert a RawLogEntry to a (1, 8) feature vector.
    Returns NumPy array of dtype float64.
    Feature order is fixed per DATA_MODEL.md.
    """
    f0 = float(entry.status_code)
    f1 = float(entry.bytes_sent)
    f2 = float(entry.request_time)
    f3 = 1.0 if entry.status_code >= 400 else 0.0
    f4 = 1.0 if entry.status_code >= 500 else 0.0
    
    # path_depth: number of segments in path (e.g. /api/health -> 2, / -> 1)
    segments = [s for s in entry.path.split("/") if s]
    f5 = float(max(1, len(segments)))
    
    # method_encoded: GET=0, POST=1, PUT=2, DELETE=3, other=4
    method_map = {"GET": 0.0, "POST": 1.0, "PUT": 2.0, "DELETE": 3.0}
    f6 = method_map.get(entry.method.upper(), 4.0)
    
    f7 = float(entry.timestamp.hour)
    
    return np.array([[f0, f1, f2, f3, f4, f5, f6, f7]], dtype=np.float64)
