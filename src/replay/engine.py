"""Deterministic event replay engine for pump-ml."""

from __future__ import annotations

from datetime import timedelta
from typing import Dict, Iterable, List, Optional

from src.logger import get_logger
from src.parsing.bundle_detector import BundleDetector
from src.parsing.schemas import ParsedEvent
from src.replay.models import ReplayResult, ReplayStep, TokenState

logger = get_logger(__name__)


class ReplayEngine:
    """Replay engine for deterministic historical event replay."""

    def __init__(
        self,
        detect_bundles: bool = True,
        bundle_threshold_ms: int = 3,
    ):
        self.detect_bundles = detect_bundles
        self.bundle_detector = (
            BundleDetector(bundle_threshold_ms=bundle_threshold_ms)
            if detect_bundles
            else None
        )

    def replay(
        self,
        events: Iterable[ParsedEvent],
        max_minutes: Optional[int] = None,
        until_timestamp: Optional[int] = None,
    ) -> ReplayResult:
        """
        Replay a stream of parsed events deterministically.

        Args:
            events: Parsed events from replay archives
            max_minutes: Limit replay window from first event in minutes
            until_timestamp: Absolute cutoff timestamp in milliseconds

        Returns:
            ReplayResult containing state and timeline
        """
        parsed_events = [event for event in events if event is not None]
        if not parsed_events:
            return ReplayResult(
                processed_events=0,
                processed_bundles=0,
                skipped_events=0,
                token_states={},
                timeline=[],
            )

        sorted_events = sorted(
            parsed_events,
            key=lambda event: (event.timestamp, event.signature),
        )

        start_ts = sorted_events[0].timestamp
        cutoff_ts = None
        if max_minutes is not None:
            cutoff_ts = start_ts + int(timedelta(minutes=max_minutes).total_seconds() * 1000)
        if until_timestamp is not None:
            cutoff_ts = min(cutoff_ts, until_timestamp) if cutoff_ts is not None else until_timestamp

        token_states: Dict[str, TokenState] = {}
        timeline: List[ReplayStep] = []
        processed_events = 0
        processed_bundles = 0
        skipped_events = 0

        valid_events = [event for event in sorted_events if event.is_valid()]
        invalid_count = len(sorted_events) - len(valid_events)
        skipped_events += invalid_count

        if self.detect_bundles and self.bundle_detector is not None:
            bundles = self.bundle_detector.detect_bundles(valid_events)
            for bundle in bundles:
                if cutoff_ts is not None and bundle.timestamp > cutoff_ts:
                    break
                processed_bundles += 1
                self._apply_bundle(bundle, token_states, timeline)
                processed_events += bundle.event_count
        else:
            for event in valid_events:
                if cutoff_ts is not None and event.timestamp > cutoff_ts:
                    break
                self._apply_event(event, token_states, timeline)
                processed_events += 1

        return ReplayResult(
            processed_events=processed_events,
            processed_bundles=processed_bundles,
            skipped_events=skipped_events,
            token_states=token_states,
            timeline=timeline,
        )

    def _apply_bundle(
        self,
        bundle,
        token_states: Dict[str, TokenState],
        timeline: List[ReplayStep],
    ) -> None:
        """Apply a bundle atomically to replay state."""
        if not bundle.events:
            return

        mint = bundle.mint
        token_state = token_states.setdefault(mint, TokenState(mint=mint))

        for event in bundle.events:
            token_state.apply_event(event)

        timeline.append(
            ReplayStep(
                timestamp=bundle.timestamp,
                mint=mint,
                event_count=bundle.event_count,
                bundle_id=bundle.bundle_id,
                events=bundle.events,
                state_after=token_state.snapshot(),
            )
        )

    def _apply_event(
        self,
        event: ParsedEvent,
        token_states: Dict[str, TokenState],
        timeline: List[ReplayStep],
    ) -> None:
        """Apply a single event to replay state."""
        mint = event.mint
        token_state = token_states.setdefault(mint, TokenState(mint=mint))
        token_state.apply_event(event)

        timeline.append(
            ReplayStep(
                timestamp=event.timestamp,
                mint=mint,
                event_count=1,
                bundle_id=None,
                events=[event],
                state_after=token_state.snapshot(),
            )
        )
