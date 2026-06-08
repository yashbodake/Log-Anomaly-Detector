import pytest
from datetime import datetime, timezone
from app.ingest.parser import parse_nginx_line, parse_json_line, parse_log_line

def test_parse_nginx_valid_line():
    line = '127.0.0.1 - frank [10/Oct/2024:13:55:36 -0700] "GET /api/v1/users HTTP/1.1" 200 2326'
    entry = parse_nginx_line(line)
    assert entry is not None
    assert entry.remote_addr == "127.0.0.1"
    assert entry.method == "GET"
    assert entry.path == "/api/v1/users"
    assert entry.status_code == 200
    assert entry.bytes_sent == 2326
    assert entry.request_time == 0.0
    # 13:55:36 -0700 is 20:55:36 UTC
    assert entry.timestamp == datetime(2024, 10, 10, 20, 55, 36, tzinfo=timezone.utc)

def test_parse_nginx_malformed_returns_none():
    assert parse_nginx_line("this is not a log line") is None
    assert parse_nginx_line('127.0.0.1 - - [bad-date] "GET / HTTP/1.1" 200 123') is None
    assert parse_nginx_line('127.0.0.1 - - [10/Oct/2024:13:55:36 -0700] "GET / HTTP/1.1" bad 123') is None
    assert parse_nginx_line('127.0.0.1 - - [10/Oct/2024:13:55:36 -0700] "GET / HTTP/1.1" 200 bad') is None

def test_parse_json_line():
    line = '{"timestamp":"2024-10-10T13:55:36Z","remote_addr":"127.0.0.1","method":"GET","path":"/api/v1/users","status":200,"bytes":2326,"request_time":0.045}'
    entry = parse_json_line(line)
    assert entry is not None
    assert entry.remote_addr == "127.0.0.1"
    assert entry.method == "GET"
    assert entry.path == "/api/v1/users"
    assert entry.status_code == 200
    assert entry.bytes_sent == 2326
    assert entry.request_time == 0.045
    assert entry.timestamp == datetime(2024, 10, 10, 13, 55, 36, tzinfo=timezone.utc)

def test_parse_json_malformed_returns_none():
    assert parse_json_line("{invalid json") is None
    # Missing required fields
    assert parse_json_line('{"remote_addr":"127.0.0.1"}') is None
    # Bad timestamp format
    assert parse_json_line('{"timestamp":"bad-time","remote_addr":"127.0.0.1","method":"GET","path":"/","status":200,"bytes":123}') is None

def test_parse_log_line_helper():
    nginx_line = '127.0.0.1 - - [10/Oct/2024:13:55:36 -0700] "GET / HTTP/1.1" 200 123'
    json_line = '{"timestamp":"2024-10-10T13:55:36Z","remote_addr":"127.0.0.1","method":"GET","path":"/","status":200,"bytes":123}'
    
    assert parse_log_line(nginx_line, "nginx") is not None
    assert parse_log_line(json_line, "json") is not None
