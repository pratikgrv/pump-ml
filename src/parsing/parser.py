"""Event parser: convert raw replay events to structured ParsedEvent objects."""

import json
from typing import Optional, Generator, Union

from src.parsing.schemas import (
    RawReplayEvent,
    ParsedEvent,
    EventBatch,
    SwapEvent,
    TransferEvent,
    TokenCreatedEvent,
)
from src.parsing.bundle_detector import BundleDetector
from src.logger import get_logger

logger = get_logger(__name__)


class EventParser:
    """Parse raw replay events into structured ParsedEvent objects.
    
    Handles:
    - Event type detection
    - Field extraction and validation
    - Error handling and reporting
    - Bundle detection (optional)
    """

    def __init__(
        self,
        detect_bundles: bool = False,
        bundle_threshold_ms: int = 3,
    ):
        """
        Initialize parser.

        Args:
            detect_bundles: Enable Jito bundle detection
            bundle_threshold_ms: Bundle detection threshold in milliseconds
        """
        self.detect_bundles = detect_bundles
        self.bundle_detector = (
            BundleDetector(bundle_threshold_ms=bundle_threshold_ms)
            if detect_bundles
            else None
        )

    def parse_raw_event(self, raw_event: dict) -> ParsedEvent:
        """
        Parse a single raw event from replay stream.

        Args:
            raw_event: Raw event dict from JSONL

        Returns:
            ParsedEvent (may contain error if parsing failed)
        """
        try:
            # Replay API uses 'txType' instead of 'event_type'
            event_type = raw_event.get("txType", raw_event.get("event_type", "")).lower()
            timestamp = raw_event.get("timestamp")
            signature = raw_event.get("signature")
            mint = raw_event.get("mint")

            # Validate required fields
            if not timestamp or not isinstance(timestamp, (int, float)):
                return ParsedEvent(
                    timestamp=0,
                    signature="unknown",
                    mint="unknown",
                    event_type="other",
                    error=f"Missing or invalid timestamp: {type(timestamp)}",
                    raw_event=raw_event,
                )

            if not signature or not isinstance(signature, str):
                return ParsedEvent(
                    timestamp=int(timestamp),
                    signature="unknown",
                    mint=mint or "unknown",
                    event_type="other",
                    error="Missing or invalid signature",
                    raw_event=raw_event,
                )

            # Some events (like generic transfers) might not have a mint in some versions
            # but for Pump.fun tokens we usually expect one.
            if not mint or not isinstance(mint, str):
                mint = "unknown"

            # Parse based on event type
            if event_type in ("swap", "trade", "buy", "sell"):
                return self._parse_swap(raw_event, int(timestamp), signature, mint)
            elif event_type == "transfer":
                return self._parse_transfer(raw_event, int(timestamp), signature, mint)
            elif event_type in ("token_created", "token_launch", "create_token", "create"):
                return self._parse_token_created(raw_event, int(timestamp), signature, mint)
            elif event_type == "burn":
                return ParsedEvent(
                    timestamp=int(timestamp),
                    signature=signature,
                    mint=mint,
                    event_type="burn",
                    raw_event=raw_event,
                )
            else:
                return ParsedEvent(
                    timestamp=int(timestamp),
                    signature=signature,
                    mint=mint,
                    event_type="other",
                    raw_event=raw_event,
                )

        except Exception as e:
            logger.error(f"Error parsing raw event: {e}")
            return ParsedEvent(
                timestamp=0,
                signature="unknown",
                mint="unknown",
                event_type="other",
                error=f"Parse exception: {str(e)}",
                raw_event=raw_event,
            )

    def _parse_swap(
        self,
        raw_event: dict,
        timestamp: int,
        signature: str,
        mint: str,
    ) -> ParsedEvent:
        """Parse swap/trade event."""
        try:
            # Replay API has fields at top level, not inside 'data'
            data = raw_event.get("data", raw_event)

            # Map camelCase to snake_case and handle buy/sell type
            tx_type = raw_event.get("txType", "").lower()
            is_buy = tx_type == "buy" or data.get("is_buy", data.get("swap_type") == "buy")
            
            swap = SwapEvent(
                timestamp=timestamp,
                signature=signature,
                mint=mint,
                swap_type="buy" if is_buy else "sell",
                trader=data.get("txSigner", data.get("trader", data.get("user", "unknown"))),
                token_amount=data.get("tokenAmount", data.get("token_amount", data.get("amount_out", 0))),
                sol_amount=data.get("solAmount", data.get("sol_amount", data.get("amount_in", 0))),
                price=float(data.get("price", 0.0)),
            )

            return ParsedEvent(
                timestamp=timestamp,
                local_timestamp=raw_event.get("localTimestamp", raw_event.get("local_timestamp")),
                signature=signature,
                mint=mint,
                event_type="swap",
                swap=swap,
                raw_event=raw_event,
            )

        except Exception as e:
            logger.warning(f"Failed to parse swap event {signature}: {e}")
            return ParsedEvent(
                timestamp=timestamp,
                signature=signature,
                mint=mint,
                event_type="swap",
                error=f"Swap parse error: {str(e)}",
                raw_event=raw_event,
            )

    def _parse_transfer(
        self,
        raw_event: dict,
        timestamp: int,
        signature: str,
        mint: str,
    ) -> ParsedEvent:
        """Parse transfer event."""
        try:
            # Replay API has fields at top level, not inside 'data'
            data = raw_event.get("data", raw_event)

            # Replay API 'transfer' events often have a 'transfers' list
            transfers = data.get("transfers", [])
            if transfers and isinstance(transfers, list):
                # Use the first transfer in the list
                t = transfers[0]
                from_address = t.get("from", "unknown")
                to_address = t.get("to", "unknown")
                amount = t.get("amount", 0)
                # Update mint if it's in the transfer object
                if mint == "unknown":
                    mint = t.get("mint", "unknown")
            else:
                from_address = data.get("from", "unknown")
                to_address = data.get("to", "unknown")
                amount = data.get("amount", 0)

            transfer = TransferEvent(
                timestamp=timestamp,
                signature=signature,
                mint=mint,
                from_address=from_address,
                to_address=to_address,
                amount=amount,
            )

            return ParsedEvent(
                timestamp=timestamp,
                local_timestamp=raw_event.get("localTimestamp", raw_event.get("local_timestamp")),
                signature=signature,
                mint=mint,
                event_type="transfer",
                transfer=transfer,
                raw_event=raw_event,
            )

        except Exception as e:
            logger.warning(f"Failed to parse transfer event {signature}: {e}")
            return ParsedEvent(
                timestamp=timestamp,
                signature=signature,
                mint=mint,
                event_type="transfer",
                error=f"Transfer parse error: {str(e)}",
                raw_event=raw_event,
            )

    def _parse_token_created(
        self,
        raw_event: dict,
        timestamp: int,
        signature: str,
        mint: str,
    ) -> ParsedEvent:
        """Parse token creation event."""
        try:
            # Replay API has fields at top level, not inside 'data'
            data = raw_event.get("data", raw_event)

            token_created = TokenCreatedEvent(
                timestamp=timestamp,
                signature=signature,
                mint=mint,
                creator=data.get("creator", data.get("txSigner", "unknown")),
                name=data.get("name", ""),
                symbol=data.get("symbol", ""),
                decimals=data.get("decimals", 9),
            )

            return ParsedEvent(
                timestamp=timestamp,
                local_timestamp=raw_event.get("localTimestamp", raw_event.get("local_timestamp")),
                signature=signature,
                mint=mint,
                event_type="token_created",
                token_created=token_created,
                raw_event=raw_event,
            )

        except Exception as e:
            logger.warning(f"Failed to parse token_created event {signature}: {e}")
            return ParsedEvent(
                timestamp=timestamp,
                signature=signature,
                mint=mint,
                event_type="token_created",
                error=f"TokenCreated parse error: {str(e)}",
                raw_event=raw_event,
            )

    def parse_stream(
        self,
        raw_events_stream: Generator[dict, None, None],
    ) -> Generator[ParsedEvent, None, None]:
        """
        Parse raw events from stream and yield ParsedEvent objects.

        Args:
            raw_events_stream: Generator of raw event dicts

        Yields:
            ParsedEvent objects
        """
        for raw_event in raw_events_stream:
            yield self.parse_raw_event(raw_event)

    def parse_batch(
        self,
        raw_events: list[dict],
        file_path: str = "unknown",
    ) -> EventBatch:
        """
        Parse a batch of raw events and optionally detect bundles.

        Args:
            raw_events: List of raw event dicts
            file_path: Source file path for reference

        Returns:
            EventBatch with parsed events and bundles (if enabled)
        """
        if not raw_events:
            return EventBatch(
                file_path=file_path,
                event_count=0,
                start_timestamp=0,
                end_timestamp=0,
                parsing_errors=0,
                events=[],
                bundles=[],
            )

        # Parse all events
        parsed_events = [self.parse_raw_event(event) for event in raw_events]

        # Count errors
        error_count = sum(1 for e in parsed_events if e.error is not None)

        # Get timestamp range from valid events
        valid_events = [e for e in parsed_events if e.error is None]
        if valid_events:
            start_ts = min(e.timestamp for e in valid_events)
            end_ts = max(e.timestamp for e in valid_events)
        else:
            start_ts = end_ts = 0

        # Detect bundles if enabled
        bundles = None
        if self.detect_bundles and valid_events:
            bundles = self.bundle_detector.detect_bundles(valid_events)

        return EventBatch(
            file_path=file_path,
            event_count=len(parsed_events),
            start_timestamp=start_ts,
            end_timestamp=end_ts,
            parsing_errors=error_count,
            events=parsed_events,
            bundles=bundles,
        )
