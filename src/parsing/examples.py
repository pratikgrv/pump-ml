"""Example usage of the parsing module."""

from src.ingestion.downloader import ReplayDataDownloader
from src.parsing.parser import EventParser

# Initialize components
downloader = ReplayDataDownloader()
parser = EventParser(detect_bundles=True)

# Example: Download a single hour and parse events
print("Example: Download and parse single hour")
from datetime import datetime

date = datetime(2026, 4, 18)
hour = 1

print(f"Downloading events for {date.date()} hour {hour:02d}...")

# Raw events
raw_events = list(downloader.download_and_process(date, hour))
print(f"Downloaded {len(raw_events)} raw events")

# Parse and detect bundles
if raw_events:
    batch = parser.parse_batch(raw_events[:100], file_path=f"{date.date()}/{hour:02d}.jsonl.zst")
    
    print(f"\n📊 Parsing Results:")
    print(f"  Events: {batch.event_count}")
    print(f"  Errors: {batch.parsing_errors}")
    print(f"  Success Rate: {batch.success_rate:.1%}")
    
    if batch.bundles:
        print(f"\n🔗 Bundle Detection Results:")
        print(f"  Bundles detected: {len(batch.bundles)}")
        for i, bundle in enumerate(batch.bundles[:5], 1):
            print(f"    Bundle {i}: {bundle.event_count} events on {bundle.mint}")
            print(f"      Duration: {bundle.duration_ms}ms, Atomic: {bundle.is_atomic}")
    
    # Show sample parsed events
    print(f"\n📝 Sample Parsed Events:")
    for i, event in enumerate(batch.events[:5], 1):
        print(f"  Event {i}: {event.event_type} (mint={event.mint[:10]}...)")
        if event.swap:
            print(f"    Swap: {event.swap.swap_type.upper()} {event.swap.token_amount} tokens")
