"""Example usage of the ingestion downloader."""

from datetime import datetime
from src.ingestion.downloader import ReplayDataDownloader

# Initialize downloader
downloader = ReplayDataDownloader()

# Example 1: Download a single hour
print("Example 1: Download single hour")
date = datetime(2024, 1, 15)
for event in downloader.download_and_process(date, hour=5):
    print(f"Event: {event}")
    # Process event...
    break  # Just show one

# Example 2: Download entire day
print("\nExample 2: Download entire day")
event_count = 0
for file_path, event in downloader.download_date_range(
    start_date=datetime(2024, 1, 15),
    end_date=datetime(2024, 1, 15),
    hours=None,  # All hours
):
    event_count += 1
    if event_count > 5:
        break
    print(f"From {file_path}: {event}")

# Example 3: Download specific hours over a range
print("\nExample 3: Download specific hours over multiple days")
event_count = 0
for file_path, event in downloader.download_date_range(
    start_date=datetime(2024, 1, 15),
    end_date=datetime(2024, 1, 16),
    hours=[0, 1, 2],  # Only hours 0, 1, 2
):
    event_count += 1
    if event_count > 5:
        break
    print(f"From {file_path}: {event}")

print(f"\nTotal events processed: {event_count}")
