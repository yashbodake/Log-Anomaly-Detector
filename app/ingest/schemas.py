from pydantic import BaseModel, Field, ConfigDict
from typing import Literal, List, Dict, Optional
from datetime import datetime

class LogLineRequestSchema(BaseModel):
    raw_line: str = Field(..., description="The raw log line to ingest")
    format: Literal["nginx", "json"] = Field(default="nginx", description="Format of the log line")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "raw_line": '127.0.0.1 - frank [10/Oct/2024:13:55:36 -0700] "GET /api/v1/users HTTP/1.1" 200 2326',
                "format": "nginx"
            }
        }
    )

class BatchRequestSchema(BaseModel):
    entries: List[LogLineRequestSchema] = Field(..., description="List of log lines to ingest")

class ScoredResultSchema(BaseModel):
    raw_line: str = Field(..., description="The original unparsed log line")
    timestamp: str = Field(..., description="ISO-8601 UTC timestamp")
    remote_addr: str = Field(..., description="IP address of the client")
    status_code: int = Field(..., description="HTTP status code")
    bytes_sent: int = Field(..., description="Bytes sent in response body")
    anomaly_score: Optional[float] = Field(default=None, description="Normalised anomaly score in range [0, 1]")
    is_anomaly: Optional[bool] = Field(default=None, description="True if anomaly_score >= ANOMALY_THRESHOLD")
    top_features: Optional[List[str]] = Field(default=None, description="List of up to 3 highest deviating features")
    features: Dict[str, float] = Field(..., description="All 8 extracted features")

class BatchResponseSchema(BaseModel):
    total: int = Field(..., description="Total lines in request")
    anomaly_count: int = Field(..., description="Total anomalies identified")
    results: List[ScoredResultSchema] = Field(..., description="List of scored result entries")

class FileUploadResponseSchema(BaseModel):
    filename: str = Field(..., description="Name of uploaded file")
    total_lines: int = Field(..., description="Total lines in the file")
    parsed_lines: int = Field(..., description="Number of successfully parsed lines")
    skipped_lines: int = Field(..., description="Number of skipped/malformed lines")
    anomaly_count: int = Field(..., description="Total anomalies identified")
    anomalies: List[ScoredResultSchema] = Field(..., description="List of scored result entries flagged as anomalies")
