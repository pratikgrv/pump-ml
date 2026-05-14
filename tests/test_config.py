"""Unit test for configuration."""

import pytest
from pathlib import Path

from src.config import Config


class TestConfig:
    """Test configuration loading."""

    def test_config_paths_exist(self):
        """Test that configured paths exist or can be created."""
        assert Config.PROJECT_ROOT.exists()
        assert Config.DATA_ROOT.exists()
        assert Config.DATA_RAW.exists()
        assert Config.DATA_PARQUET.exists()
        assert Config.DATA_FEATURES.exists()
        assert Config.DATA_MODELS.exists()

    def test_config_api_port_is_int(self):
        """Test that API port is an integer."""
        assert isinstance(Config.API_PORT, int)
        assert 1 <= Config.API_PORT <= 65535

    def test_config_api_host_is_string(self):
        """Test that API host is a string."""
        assert isinstance(Config.API_HOST, str)

    def test_config_prediction_window_is_positive(self):
        """Test that prediction window is positive."""
        assert Config.PREDICTION_WINDOW_MINUTES > 0


class TestConfigPaths:
    """Test that configuration provides absolute paths."""

    def test_all_paths_are_absolute(self):
        """Test that all path attributes are absolute."""
        for attr_name in dir(Config):
            attr = getattr(Config, attr_name)
            if isinstance(attr, Path):
                assert attr.is_absolute(), f"{attr_name} is not absolute: {attr}"
