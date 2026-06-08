import os
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    ANOMALY_THRESHOLD: float = Field(default=0.5)
    MODEL_PATH: str = Field(default="data/model/isolation_forest.joblib")
    MAX_BATCH_SIZE: int = Field(default=1000)
    MAX_FILE_SIZE_MB: int = Field(default=10)
    LOG_LEVEL: str = Field(default="INFO")
    ALERT_STORE_MAXLEN: int = Field(default=500)

    # Use SettingsConfigDict for Pydantic v2 Settings configuration
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
