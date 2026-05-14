"""Replay data downloader and decompression module."""

import io
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Generator, Optional

import requests
import zstandard as zstd

from src.config import Config
from src.logger import get_logger

logger = get_logger(__name__)


class ReplayDataDownloader:
    """Download and decompress replay data from Pump API."""

    def __init__(
        self,
        base_url: str = Config.REPLAY_DATA_BASE_URL,
        local_path: Path = Config.REPLAY_DATA_LOCAL_PATH,
        timeout: int = 30,
        max_retries: int = 3,
    ):
        """
        Initialize the downloader.

        Args:
            base_url: Base URL for replay API
            local_path: Local storage path for downloaded files
            timeout: HTTP request timeout in seconds
            max_retries: Maximum number of retry attempts for failed requests
        """
        self.base_url = base_url
        self.local_path = Path(local_path)
        self.timeout = timeout
        self.max_retries = max_retries

        # Ensure local path exists
        self.local_path.mkdir(parents=True, exist_ok=True)

    def build_url(self, date: datetime, hour: int) -> str:
        """
        Build URL for a specific date and hour.

        Args:
            date: Date object
            hour: Hour (0-23)

        Returns:
            Full URL to replay data file
        """
        year = date.year
        month = f"{date.month:02d}"
        day = f"{date.day:02d}"
        hour_str = f"{hour:02d}"
        return f"{self.base_url}/{year}/{month}/{day}/{hour_str}.jsonl.zst"

    def build_local_path(self, date: datetime, hour: int) -> Path:
        """
        Build local file path for a specific date and hour.

        Args:
            date: Date object
            hour: Hour (0-23)

        Returns:
            Local path where file will be stored
        """
        year = f"{date.year:04d}"
        month = f"{date.month:02d}"
        day = f"{date.day:02d}"
        hour_str = f"{hour:02d}"

        local_dir = self.local_path / year / month / day
        local_dir.mkdir(parents=True, exist_ok=True)

        return local_dir / f"{hour_str}.jsonl.zst"

    def download_raw(
        self,
        url: str,
        local_path: Path,
        force: bool = False,
    ) -> bool:
        """
        Download a single file from replay API.

        Args:
            url: Full URL to download
            local_path: Path to save file
            force: Force download even if file exists

        Returns:
            True if successful, False otherwise
        """
        if local_path.exists() and not force:
            logger.info(f"File already exists: {local_path}")
            return True

        logger.info(f"Downloading: {url}")

        for attempt in range(self.max_retries):
            try:
                response = requests.get(
                    url,
                    timeout=self.timeout,
                    stream=True,
                )
                response.raise_for_status()

                # Write to temporary file first
                temp_path = local_path.with_suffix(".tmp")
                with open(temp_path, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)

                # Move to final location
                temp_path.replace(local_path)
                logger.info(f"Downloaded successfully: {local_path}")
                return True

            except requests.RequestException as e:
                logger.warning(
                    f"Download attempt {attempt + 1}/{self.max_retries} failed: {e}"
                )
                if attempt == self.max_retries - 1:
                    logger.error(f"Failed to download after {self.max_retries} attempts: {url}")
                    return False

        return False

    def decompress_stream(self, zst_path: Path) -> Generator[dict, None, None]:
        """
        Stream decompressed JSONL events from zstd file.

        Args:
            zst_path: Path to .jsonl.zst file

        Yields:
            Parsed JSON objects (dicts)

        Raises:
            FileNotFoundError: If file doesn't exist
            zstandard.ZstdError: If decompression fails
            json.JSONDecodeError: If JSON parsing fails
        """
        if not zst_path.exists():
            raise FileNotFoundError(f"File not found: {zst_path}")

        dctx = zstd.ZstdDecompressor()

        with open(zst_path, "rb") as f:
            with dctx.stream_reader(f) as reader:
                # Wrap reader with TextIOWrapper for line-by-line reading
                text_stream = io.TextIOWrapper(reader, encoding="utf-8")
                for line_num, line in enumerate(text_stream, 1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError as e:
                        logger.error(
                            f"JSON decode error at line {line_num} in {zst_path}: {e}"
                        )
                        raise


    def download_and_process(
        self,
        date: datetime,
        hour: int,
        force: bool = False,
    ) -> Generator[dict, None, None]:
        """
        Download a file and stream decompressed events.

        Args:
            date: Date object
            hour: Hour (0-23)
            force: Force download even if file exists

        Yields:
            Parsed JSON events

        Raises:
            ValueError: If hour is invalid
        """
        if not 0 <= hour <= 23:
            raise ValueError(f"Hour must be 0-23, got {hour}")

        url = self.build_url(date, hour)
        local_path = self.build_local_path(date, hour)

        # Download if needed
        if not self.download_raw(url, local_path, force=force):
            raise RuntimeError(f"Failed to download: {url}")

        # Stream decompressed events
        yield from self.decompress_stream(local_path)

    def download_date_range(
        self,
        start_date: datetime,
        end_date: Optional[datetime] = None,
        hours: Optional[list[int]] = None,
        force: bool = False,
    ) -> Generator[tuple[str, dict], None, None]:
        """
        Download and process all files in a date range.

        Args:
            start_date: Start date (inclusive)
            end_date: End date (inclusive), defaults to start_date
            hours: List of hours to download (0-23), defaults to all hours
            force: Force download even if files exist

        Yields:
            Tuple of (file_path, event_dict)

        Raises:
            ValueError: If date range is invalid
        """
        if end_date is None:
            end_date = start_date

        if start_date > end_date:
            raise ValueError(f"start_date ({start_date}) must be <= end_date ({end_date})")

        if hours is None:
            hours = list(range(24))

        # Validate hours
        if not all(0 <= h <= 23 for h in hours):
            raise ValueError("All hours must be 0-23")

        current_date = start_date
        while current_date <= end_date:
            for hour in hours:
                try:
                    url = self.build_url(current_date, hour)
                    local_path = self.build_local_path(current_date, hour)

                    # Download if needed
                    if not self.download_raw(url, local_path, force=force):
                        logger.warning(f"Skipping failed download: {url}")
                        continue

                    # Stream events
                    for event in self.decompress_stream(local_path):
                        yield (str(local_path), event)

                except Exception as e:
                    logger.error(
                        f"Error processing {current_date.date()} hour {hour}: {e}"
                    )
                    continue

            current_date += timedelta(days=1)
