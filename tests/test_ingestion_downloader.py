"""Tests for ingestion downloader."""

import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests
import zstandard as zstd

from src.ingestion.downloader import ReplayDataDownloader
from src.ingestion.schemas import ReplayEvent


class TestReplayDataDownloader:
    """Test suite for ReplayDataDownloader."""

    @pytest.fixture
    def downloader(self) -> ReplayDataDownloader:
        """Create a downloader instance for testing."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            yield ReplayDataDownloader(local_path=tmp_dir)

    @pytest.fixture
    def sample_event(self) -> dict:
        """Sample event for testing."""
        return {
            "timestamp": 1705276800000,
            "event_type": "swap",
            "mint": "HZ1JjwEjwQXt868jGkraXE87zKYVeoib4mVSstpump",
            "data": {
                "amount_in": 1000000,
                "amount_out": 5000000,
            },
        }

    def test_build_url(self, downloader):
        """Test URL construction."""
        date = datetime(2024, 1, 15)
        url = downloader.build_url(date, 5)
        assert url == "https://replay.pumpapi.io/2024/01/15/05.jsonl.zst"

    def test_build_url_with_different_base(self):
        """Test URL construction with custom base."""
        downloader = ReplayDataDownloader(base_url="https://custom.example.com")
        date = datetime(2024, 12, 31)
        url = downloader.build_url(date, 23)
        assert url == "https://custom.example.com/2024/12/31/23.jsonl.zst"

    def test_build_local_path(self, downloader):
        """Test local path construction."""
        date = datetime(2024, 1, 15)
        path = downloader.build_local_path(date, 5)
        assert path.name == "05.jsonl.zst"
        assert "2024" in str(path)
        assert "01" in str(path)
        assert "15" in str(path)

    def test_build_local_path_directory_creation(self, downloader):
        """Test that local path creates parent directories."""
        date = datetime(2024, 1, 15)
        path = downloader.build_local_path(date, 5)
        assert path.parent.exists()

    def test_decompress_stream(self, downloader, sample_event):
        """Test decompressing JSONL from zstd file."""
        # Create a zstd compressed JSONL file
        with tempfile.NamedTemporaryFile(suffix=".jsonl.zst", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            # Write compressed events
            events = [sample_event, sample_event]
            cctx = zstd.ZstdCompressor()

            with open(tmp_path, "wb") as f:
                for event in events:
                    line = json.dumps(event) + "\n"
                    compressed = cctx.compress(line.encode())
                    f.write(compressed)

            # Decompress and verify
            decompressed_events = list(downloader.decompress_stream(tmp_path))
            assert len(decompressed_events) == 2
            assert decompressed_events[0] == sample_event
            assert decompressed_events[1] == sample_event

        finally:
            tmp_path.unlink()

    def test_decompress_stream_file_not_found(self, downloader):
        """Test decompression with missing file."""
        with pytest.raises(FileNotFoundError):
            list(downloader.decompress_stream(Path("/nonexistent/file.zst")))

    def test_decompress_stream_invalid_json(self, downloader):
        """Test decompression with invalid JSON."""
        with tempfile.NamedTemporaryFile(suffix=".jsonl.zst", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            # Write invalid JSON
            cctx = zstd.ZstdCompressor()
            with open(tmp_path, "wb") as f:
                invalid_line = "invalid json\n"
                compressed = cctx.compress(invalid_line.encode())
                f.write(compressed)

            # Should raise JSONDecodeError
            with pytest.raises(json.JSONDecodeError):
                list(downloader.decompress_stream(tmp_path))

        finally:
            tmp_path.unlink()

    def test_download_and_process_invalid_hour(self, downloader):
        """Test download with invalid hour."""
        date = datetime(2024, 1, 15)

        with pytest.raises(ValueError, match="Hour must be 0-23"):
            list(downloader.download_and_process(date, hour=24))

    @patch("src.ingestion.downloader.requests.get")
    def test_download_raw_success(self, mock_get, downloader):
        """Test successful download."""
        # Mock response
        mock_response = MagicMock()
        mock_response.iter_content = MagicMock(
            return_value=[b"test data chunk"]
        )
        mock_get.return_value = mock_response

        date = datetime(2024, 1, 15)
        url = downloader.build_url(date, 5)
        local_path = downloader.build_local_path(date, 5)

        result = downloader.download_raw(url, local_path)

        assert result is True
        assert local_path.exists()
        mock_get.assert_called_once()

    @patch("src.ingestion.downloader.requests.get")
    def test_download_raw_already_exists(self, mock_get, downloader):
        """Test download skipped if file exists."""
        date = datetime(2024, 1, 15)
        local_path = downloader.build_local_path(date, 5)
        local_path.write_text("existing content")

        url = downloader.build_url(date, 5)
        result = downloader.download_raw(url, local_path, force=False)

        assert result is True
        assert mock_get.call_count == 0  # No download attempt

    @patch("src.ingestion.downloader.requests.get")
    def test_download_raw_force(self, mock_get, downloader):
        """Test force re-download."""
        mock_response = MagicMock()
        mock_response.iter_content = MagicMock(
            return_value=[b"new data"]
        )
        mock_get.return_value = mock_response

        date = datetime(2024, 1, 15)
        local_path = downloader.build_local_path(date, 5)
        local_path.write_text("old content")

        url = downloader.build_url(date, 5)
        result = downloader.download_raw(url, local_path, force=True)

        assert result is True
        mock_get.assert_called_once()

    @patch("src.ingestion.downloader.requests.get")
    def test_download_raw_retry_on_failure(self, mock_get, downloader):
        """Test retry logic on download failure."""
        downloader.max_retries = 2
        downloader.timeout = 1

        # Fail all retries
        mock_get.side_effect = requests.RequestException("Network error")

        date = datetime(2024, 1, 15)
        url = downloader.build_url(date, 5)
        local_path = downloader.build_local_path(date, 5)

        result = downloader.download_raw(url, local_path)

        assert result is False
        assert mock_get.call_count == 2

    def test_download_date_range_invalid(self, downloader):
        """Test date range validation."""
        start = datetime(2024, 1, 20)
        end = datetime(2024, 1, 10)

        with pytest.raises(ValueError, match="start_date.*must be.*end_date"):
            list(downloader.download_date_range(start, end))

    def test_download_date_range_invalid_hours(self, downloader):
        """Test hour validation."""
        start = datetime(2024, 1, 15)

        with pytest.raises(ValueError, match="hours must be 0-23"):
            list(downloader.download_date_range(start, hours=[0, 24]))

    def test_download_date_range_single_day(self, downloader):
        """Test single day range defaults correctly."""
        start = datetime(2024, 1, 15)

        # Should not raise
        result = list(downloader.download_date_range(start, end_date=None, hours=[0]))

        # Will fail on actual download, but structure should be correct
        # Just verify it doesn't crash on setup


class TestReplayEvent:
    """Test suite for ReplayEvent schema."""

    def test_replay_event_creation(self):
        """Test creating a ReplayEvent."""
        event = ReplayEvent(
            timestamp=1705276800000,
            event_type="swap",
            mint="HZ1JjwEjwQXt868jGkraXE87zKYVeoib4mVSstpump",
            data={"amount_in": 1000000},
        )

        assert event.timestamp == 1705276800000
        assert event.event_type == "swap"
        assert event.mint == "HZ1JjwEjwQXt868jGkraXE87zKYVeoib4mVSstpump"

    def test_replay_event_extra_fields(self):
        """Test ReplayEvent allows extra fields."""
        event = ReplayEvent(
            timestamp=1705276800000,
            event_type="swap",
            mint="test",
            data={},
            extra_field="allowed",
        )

        assert event.extra_field == "allowed"
