"""Health check and setup verification script."""

import sys
from pathlib import Path

try:
    import polars as pl
    import duckdb
    import xgboost as xgb
    import fastapi
    import pydantic

    print("✓ All core dependencies imported successfully")
except ImportError as e:
    print(f"✗ Failed to import required dependency: {e}")
    sys.exit(1)

from src.config import Config
from src.logger import get_logger

logger = get_logger(__name__)


def check_setup() -> bool:
    """
    Verify project setup is complete.

    Returns:
        True if all checks pass
    """
    checks_passed = 0
    checks_total = 0

    # Check directories
    directories = [
        ("Data root", Config.DATA_ROOT),
        ("Raw data", Config.DATA_RAW),
        ("Parquet storage", Config.DATA_PARQUET),
        ("Features", Config.DATA_FEATURES),
        ("Models", Config.DATA_MODELS),
    ]

    print("\n📁 Checking directories...")
    for name, path in directories:
        checks_total += 1
        if path.exists():
            print(f"  ✓ {name}: {path}")
            checks_passed += 1
        else:
            print(f"  ✗ {name}: {path} (missing)")

    # Check configuration
    print("\n⚙️  Configuration:")
    print(f"  Project root: {Config.PROJECT_ROOT}")
    print(f"  API host: {Config.API_HOST}:{Config.API_PORT}")
    print(f"  Log level: {Config.LOG_LEVEL}")
    print(f"  Prediction window: {Config.PREDICTION_WINDOW_MINUTES} minutes")

    # Check Python version
    import sys

    print(f"\n🐍 Python version: {sys.version}")
    if sys.version_info >= (3, 11):
        print("  ✓ Python 3.11+ required")
        checks_passed += 1
    else:
        print("  ✗ Requires Python 3.11+")
    checks_total += 1

    # Summary
    print(f"\n{'='*50}")
    print(f"Setup check: {checks_passed}/{checks_total} passed")
    print(f"{'='*50}\n")

    return checks_passed == checks_total


if __name__ == "__main__":
    success = check_setup()
    sys.exit(0 if success else 1)
