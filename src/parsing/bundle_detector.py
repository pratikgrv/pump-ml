"""Bundle detection for Jito bundles.

Detects bundles heuristically: Same token within ~3ms = same atomic transaction.
Reference: https://explorer.jito.wtf/ for validation.
"""

import hashlib
from typing import Generator

from src.parsing.schemas import ParsedEvent, EventBundle
from src.logger import get_logger

logger = get_logger(__name__)


class BundleDetector:
    """Detect Jito bundles from event stream.
    
    Key insight: Bundles are groups of transactions executed atomically
    on the same token within ~3ms. We cannot insert trades in the middle
    of a bundle during backtesting.
    """

    def __init__(
        self,
        bundle_threshold_ms: int = 3,
        same_token_only: bool = True,
    ):
        """
        Initialize bundle detector.

        Args:
            bundle_threshold_ms: Transactions within this many ms are considered bundled
            same_token_only: Only bundle transactions on same token
        """
        self.bundle_threshold_ms = bundle_threshold_ms
        self.same_token_only = same_token_only

    def detect_bundles(
        self,
        events: list[ParsedEvent],
    ) -> list[EventBundle]:
        """
        Detect bundles from a list of events.

        Args:
            events: Sorted list of ParsedEvent objects

        Returns:
            List of detected EventBundle objects
        """
        if not events:
            return []

        # Sort events by timestamp (should already be sorted)
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        bundles = []
        current_bundle_events = []
        current_mint = None
        bundle_start_time = None

        for event in sorted_events:
            # Start new bundle if:
            # 1. First event, OR
            # 2. Different token and same_token_only=True, OR
            # 3. Time gap exceeds threshold
            is_new_token = self.same_token_only and (
                current_mint is None or current_mint != event.mint
            )
            is_time_gap = (
                bundle_start_time is not None
                and event.timestamp - bundle_start_time > self.bundle_threshold_ms
            )

            if is_new_token or is_time_gap:
                # Finalize current bundle if it exists
                if current_bundle_events:
                    bundle = self._create_bundle(current_bundle_events)
                    bundles.append(bundle)

                # Start new bundle
                current_bundle_events = [event]
                current_mint = event.mint
                bundle_start_time = event.timestamp

            else:
                # Add to current bundle
                current_bundle_events.append(event)

        # Don't forget the last bundle
        if current_bundle_events:
            bundle = self._create_bundle(current_bundle_events)
            bundles.append(bundle)

        return bundles

    def _create_bundle(self, events: list[ParsedEvent]) -> EventBundle:
        """Create an EventBundle from a list of events."""
        if not events:
            raise ValueError("Cannot create bundle from empty event list")

        timestamps = [e.timestamp for e in events]
        signatures = [e.signature for e in events]
        mint = events[0].mint

        start_time = min(timestamps)
        end_time = max(timestamps)
        duration = end_time - start_time

        # Generate deterministic bundle ID from signatures
        bundle_id_input = "".join(sorted(signatures))
        bundle_id = hashlib.sha256(bundle_id_input.encode()).hexdigest()[:16]

        return EventBundle(
            bundle_id=bundle_id,
            mint=mint,
            timestamp=start_time,
            end_timestamp=end_time,
            duration_ms=duration,
            event_count=len(events),
            event_signatures=signatures,
            events=events,
        )

    def stream_bundles(
        self,
        events_stream: Generator[ParsedEvent, None, None],
    ) -> Generator[EventBundle, None, None]:
        """
        Process events from stream and yield bundles as they close.

        This is memory-efficient for large event streams.

        Args:
            events_stream: Generator of ParsedEvent objects

        Yields:
            EventBundle objects when they close
        """
        current_bundle_events = []
        current_mint = None
        bundle_start_time = None

        for event in events_stream:
            # Check if this event closes the current bundle
            is_new_token = self.same_token_only and (
                current_mint is None or current_mint != event.mint
            )
            is_time_gap = (
                bundle_start_time is not None
                and event.timestamp - bundle_start_time > self.bundle_threshold_ms
            )

            if is_new_token or is_time_gap:
                # Yield completed bundle
                if current_bundle_events:
                    yield self._create_bundle(current_bundle_events)

                # Start new bundle
                current_bundle_events = [event]
                current_mint = event.mint
                bundle_start_time = event.timestamp

            else:
                # Add to current bundle
                current_bundle_events.append(event)

        # Yield final bundle
        if current_bundle_events:
            yield self._create_bundle(current_bundle_events)


def is_bundled_with_previous(
    event: ParsedEvent,
    previous_event: ParsedEvent,
    threshold_ms: int = 3,
) -> bool:
    """
    Quick check: is this event bundled with the previous one?

    Args:
        event: Current event
        previous_event: Previous event
        threshold_ms: Bundle threshold in milliseconds

    Returns:
        True if bundled (same token, within threshold), False otherwise
    """
    same_token = event.mint == previous_event.mint
    within_threshold = event.timestamp - previous_event.timestamp <= threshold_ms
    return same_token and within_threshold
