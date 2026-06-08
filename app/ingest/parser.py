import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

@dataclass
class RawLogEntry:
    timestamp: datetime          # UTC-normalised
    remote_addr: str             # IP string, e.g. "127.0.0.1"
    method: str                  # HTTP method, e.g. "GET"
    path: str                    # URL path, e.g. "/api/v1/users"
    status_code: int             # e.g. 200, 404, 500
    bytes_sent: int              # response size in bytes
    request_time: float          # seconds (default 0.0 if not available)
    raw_line: str                # original unparsed line (for display)

# Nginx combined log format pattern:
# 127.0.0.1 - frank [10/Oct/2024:13:55:36 -0700] "GET /api/v1/users HTTP/1.1" 200 2326
# Fields are remote_addr, remote_user (ignored), time_local, request, status, body_bytes_sent
NGINX_PATTERN = re.compile(
    r'^(\S+)\s+\S+\s+\S+\s+\[([^\]]+)\]\s+"([^"]*)"\s+(\d+)\s+(\d+)(?:\s|.*)$'
)

def parse_nginx_line(line: str) -> Optional[RawLogEntry]:
    """Parse standard Nginx combined log line.
    Returns RawLogEntry if successful, None if malformed.
    """
    match = NGINX_PATTERN.match(line.strip())
    if not match:
        logger.warning(f"Malformed Nginx log line skipped: {line[:100]}")
        return None
    
    remote_addr, time_local_str, request_str, status_str, bytes_sent_str = match.groups()
    
    # Parse timestamp
    try:
        # Expected format: 10/Oct/2024:13:55:36 -0700
        dt = datetime.strptime(time_local_str, "%d/%b/%Y:%H:%M:%S %z")
        # Normalise to UTC
        dt_utc = dt.astimezone(timezone.utc)
    except Exception as e:
        logger.warning(f"Failed to parse Nginx timestamp '{time_local_str}': {e}")
        return None

    # Parse request
    request_parts = request_str.split()
    method = request_parts[0] if len(request_parts) > 0 else "GET"
    path = request_parts[1] if len(request_parts) > 1 else "/"
    
    # Exclude query parameters from path (DATA_MODEL.md example path does not show query params)
    if "?" in path:
        path = path.split("?")[0]

    try:
        status_code = int(status_str)
        bytes_sent = int(bytes_sent_str)
    except ValueError as e:
        logger.warning(f"Failed to parse status code or bytes: {e}")
        return None

    return RawLogEntry(
        timestamp=dt_utc,
        remote_addr=remote_addr,
        method=method,
        path=path,
        status_code=status_code,
        bytes_sent=bytes_sent,
        request_time=0.0,  # Default if missing in Nginx
        raw_line=line,
    )

def parse_json_line(line: str) -> Optional[RawLogEntry]:
    """Parse structured JSON log line.
    Returns RawLogEntry if successful, None if malformed or missing required fields.
    """
    try:
        data = json.loads(line.strip())
    except Exception as e:
        logger.warning(f"Failed to parse line as JSON: {e}")
        return None

    # Required fields check
    required_fields = ["timestamp", "remote_addr", "method", "path", "status", "bytes"]
    for field in required_fields:
        if field not in data:
            logger.warning(f"JSON log line missing required field '{field}': {line[:100]}")
            return None

    # Parse timestamp
    try:
        ts_str = data["timestamp"]
        # Handle Z suffix if Python version requires explicit offset
        if ts_str.endswith("Z"):
            ts_str = ts_str[:-1] + "+00:00"
        dt = datetime.fromisoformat(ts_str)
        if dt.tzinfo is None:
            dt_utc = dt.replace(tzinfo=timezone.utc)
        else:
            dt_utc = dt.astimezone(timezone.utc)
    except Exception as e:
        logger.warning(f"Failed to parse JSON timestamp '{data.get('timestamp')}': {e}")
        return None

    # Extract optional request_time
    request_time = 0.0
    if "request_time" in data:
        try:
            request_time = float(data["request_time"])
        except (ValueError, TypeError):
            pass

    return RawLogEntry(
        timestamp=dt_utc,
        remote_addr=data["remote_addr"],
        method=data["method"],
        path=data["path"],
        status_code=int(data["status"]),
        bytes_sent=int(data["bytes"]),
        request_time=request_time,
        raw_line=line,
    )

def parse_log_line(line: str, format: str = "nginx") -> Optional[RawLogEntry]:
    """Helper wrapper to parse log line based on format."""
    if format == "json":
        return parse_json_line(line)
    return parse_nginx_line(line)
