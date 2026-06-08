import numpy as np
import pytest
from datetime import datetime, timezone
from app.ingest.parser import RawLogEntry
from app.ingest.features import extract_features

def test_feature_vector_shape():
    entry = RawLogEntry(
        timestamp=datetime.now(timezone.utc),
        remote_addr="127.0.0.1",
        method="GET",
        path="/api/health",
        status_code=200,
        bytes_sent=128,
        request_time=0.015,
        raw_line="...",
    )
    features = extract_features(entry)
    assert features.shape == (1, 8)
    assert features.dtype == np.float64

def test_feature_values_mapping():
    # Test a POST request that triggers status 500 error at 3:15 AM
    entry = RawLogEntry(
        timestamp=datetime(2024, 10, 10, 3, 15, 0, tzinfo=timezone.utc),
        remote_addr="127.0.0.1",
        method="POST",
        path="/api/v1/users/create",
        status_code=500,
        bytes_sent=2048,
        request_time=0.85,
        raw_line="...",
    )
    features = extract_features(entry)
    expected = np.array([[
        500.0,      # status_code
        2048.0,     # bytes_sent
        0.85,       # request_time
        1.0,        # is_error (status >= 400)
        1.0,        # is_server_error (status >= 500)
        4.0,        # path_depth (/api/v1/users/create has 4 segments)
        1.0,        # method_encoded (POST=1)
        3.0         # hour_of_day (UTC hour is 3)
    ]], dtype=np.float64)
    
    assert np.allclose(features, expected)

def test_path_depth_edge_cases():
    # Test root path "/" depth
    entry1 = RawLogEntry(
        timestamp=datetime.now(timezone.utc),
        remote_addr="1.1.1.1",
        method="GET",
        path="/",
        status_code=200,
        bytes_sent=0,
        request_time=0.0,
        raw_line="...",
    )
    features1 = extract_features(entry1)
    assert features1[0][5] == 1.0  # path_depth defaults to 1 for "/"

    # Test trailing slash path
    entry2 = RawLogEntry(
        timestamp=datetime.now(timezone.utc),
        remote_addr="1.1.1.1",
        method="GET",
        path="/api/v1/",
        status_code=200,
        bytes_sent=0,
        request_time=0.0,
        raw_line="...",
    )
    features2 = extract_features(entry2)
    assert features2[0][5] == 2.0  # segments are ["api", "v1"] -> 2

def test_method_encoding_other():
    entry = RawLogEntry(
        timestamp=datetime.now(timezone.utc),
        remote_addr="1.1.1.1",
        method="OPTIONS",
        path="/api/health",
        status_code=200,
        bytes_sent=0,
        request_time=0.0,
        raw_line="...",
    )
    features = extract_features(entry)
    assert features[0][6] == 4.0  # other methods are encoded as 4
