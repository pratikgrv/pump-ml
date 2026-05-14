"""Configuration management for pump-ml."""

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# Load .env file
ENV_FILE = Path(__file__).parent.parent / ".env"
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)


class Config:
    """Application configuration loaded from environment."""

    # Paths
    PROJECT_ROOT = Path(__file__).parent.parent.absolute()
    DATA_ROOT = PROJECT_ROOT / "data"
    DATA_RAW = DATA_ROOT / "raw"
    DATA_PARQUET = DATA_ROOT / "parquet"
    DATA_FEATURES = DATA_ROOT / "features"
    DATA_MODELS = DATA_ROOT / "models"

    # Replay API
    REPLAY_DATA_BASE_URL = os.getenv(
        "REPLAY_DATA_BASE_URL", "https://replay.pumpapi.io"
    )
    REPLAY_DATA_LOCAL_PATH = Path(
        os.getenv("REPLAY_DATA_LOCAL_PATH", "./data/raw")
    ).absolute()

    # Model configuration
    MODEL_OUTPUT_PATH = Path(
        os.getenv("MODEL_OUTPUT_PATH", "./data/models")
    ).absolute()
    FEATURES_OUTPUT_PATH = Path(
        os.getenv("FEATURES_OUTPUT_PATH", "./data/features")
    ).absolute()

    # Inference API
    API_HOST = os.getenv("API_HOST", "127.0.0.1")
    API_PORT = int(os.getenv("API_PORT", "8000"))

    # Feature engineering
    PREDICTION_WINDOW_MINUTES = int(os.getenv("PREDICTION_WINDOW_MINUTES", "5"))
    FEATURE_AGGREGATION_INTERVAL_SECONDS = int(
        os.getenv("FEATURE_AGGREGATION_INTERVAL_SECONDS", "5")
    )

    # Backtesting
    BACKTEST_START_DATE = os.getenv("BACKTEST_START_DATE", "2024-01-01")
    BACKTEST_END_DATE = os.getenv("BACKTEST_END_DATE", "2024-12-31")

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    # Create directories if they don't exist
    @classmethod
    def ensure_directories(cls) -> None:
        """Create all necessary directories."""
        for path in [cls.DATA_RAW, cls.DATA_PARQUET, cls.DATA_FEATURES, cls.DATA_MODELS]:
            path.mkdir(parents=True, exist_ok=True)


# Initialize directories on import
Config.ensure_directories()
