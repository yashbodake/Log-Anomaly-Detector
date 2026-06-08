from pydantic import BaseModel, Field
from typing import List, Dict, Optional
from app.ingest.schemas import LogLineRequestSchema

class TrainRequestSchema(BaseModel):
    entries: List[LogLineRequestSchema] = Field(..., description="List of baseline log entries to train on")
    n_estimators: int = Field(default=100, description="Number of estimators in Isolation Forest")
    contamination: float = Field(default=0.05, description="Contamination factor for Isolation Forest")

class TrainResponseSchema(BaseModel):
    status: str = Field(default="trained", description="Status of the training process")
    n_samples: int = Field(..., description="Number of log entries used for training")
    n_estimators: int = Field(..., description="Number of estimators used")
    contamination: float = Field(..., description="Contamination factor used")
    trained_at: str = Field(..., description="UTC ISO-8601 timestamp when model was trained")
    feature_means: Dict[str, float] = Field(..., description="Calculated feature means of the baseline dataset")

class ModelStatusSchema(BaseModel):
    trained: bool = Field(..., description="Whether the model is currently trained and ready for inference")
    trained_at: Optional[str] = Field(default=None, description="UTC ISO-8601 timestamp of training")
    n_samples: Optional[int] = Field(default=None, description="Number of log entries used for training")
    n_estimators: Optional[int] = Field(default=None, description="Number of estimators used")
    contamination: Optional[float] = Field(default=None, description="Contamination factor used")
    model_path: Optional[str] = Field(default=None, description="File path to the saved model on disk")
