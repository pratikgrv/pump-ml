"""Command-line interface for data ingestion."""

import argparse
import sys
from datetime import datetime
from pathlib import Path

from src.ingestion.downloader import ReplayDataDownloader
from src.logger import get_logger

logger = get_logger(__name__)


def parse_date(date_str: str) -> datetime:
    """Parse date string in format YYYY-MM-DD."""
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Invalid date format: {date_str}. Use YYYY-MM-DD"
        )


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Download and decompress replay data from Pump API"
    )

    # Date range arguments
    date_group = parser.add_mutually_exclusive_group(required=True)
    date_group.add_argument(
        "--date",
        type=parse_date,
        help="Single date to download (YYYY-MM-DD)",
    )
    date_group.add_argument(
        "--start-date",
        type=parse_date,
        help="Start date for range (YYYY-MM-DD)",
    )

    parser.add_argument(
        "--end-date",
        type=parse_date,
        help="End date for range (YYYY-MM-DD), defaults to start date",
    )

    # Hour selection
    parser.add_argument(
        "--hours",
        type=int,
        nargs="+",
        help="Specific hours to download (0-23), defaults to all hours",
    )

    # Options
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Output directory for downloaded files",
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if files exist",
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="HTTP request timeout in seconds (default: 30)",
    )

    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Maximum download retry attempts (default: 3)",
    )

    args = parser.parse_args()

    # Validate and setup
    if args.start_date and not args.end_date:
        args.end_date = args.start_date

    if args.hours:
        if not all(0 <= h <= 23 for h in args.hours):
            parser.error("Hours must be between 0 and 23")

    # Initialize downloader
    downloader_kwargs = {
        "timeout": args.timeout,
        "max_retries": args.max_retries,
    }
    if args.output_dir:
        downloader_kwargs["local_path"] = args.output_dir

    downloader = ReplayDataDownloader(**downloader_kwargs)

    try:
        # Download
        if args.date:
            hour = args.hours[0] if args.hours else 0
            logger.info(f"Downloading data for {args.date.date()} hour {hour:02d}")
            
            event_count = 0
            for event in downloader.download_and_process(
                args.date,
                hour=hour,
                force=args.force,
            ):
                event_count += 1
                if event_count % 10000 == 0:
                    logger.info(f"Processed {event_count} events")

            logger.info(f"Total events processed: {event_count}")

        else:  # Date range
            logger.info(
                f"Downloading data from {args.start_date.date()} to {args.end_date.date()}"
            )
            event_count = 0
            for file_path, event in downloader.download_date_range(
                args.start_date,
                args.end_date,
                hours=args.hours,
                force=args.force,
            ):
                event_count += 1
                if event_count % 10000 == 0:
                    logger.info(f"Processed {event_count} events from {file_path}")

            logger.info(f"Total events processed: {event_count}")

    except Exception as e:
        logger.error(f"Download failed: {e}")
        sys.exit(1)

    logger.info("Download completed successfully")


if __name__ == "__main__":
    main()
