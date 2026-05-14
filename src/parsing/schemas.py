"""Event schema definitions for Pump.fun events.

Supports both raw ingestion events and parsed/structured events.
Critical: Handles Jito bundle detection via timestamp proximity and token grouping.
"""

from typing import Any, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict


# ============================================================================
# Raw Event from Replay Stream
# ============================================================================


class RawReplayEvent(BaseModel):
    """Minimal raw event from replay.pumpapi.io stream (JSONL).
    
    This is what comes directly from the replay archives before parsing.
    Schema is flexible to accommodate various event types.
    """

    timestamp: int = Field(..., description="Event timestamp in milliseconds (UTC)")
    local_timestamp: Optional[int] = Field(
        None, description="Timestamp when received by replay server (Frankfurt)"
    )
    signature: str = Field(..., description="Transaction signature (unique identifier)")
    mint: str = Field(..., description="Token mint address")
    event_type: str = Field(..., description="Event type (swap, transfer, token_created, etc)")

    # Flexible data payload
    data: dict[str, Any] = Field(default_factory=dict, description="Event-specific data")

    model_config = ConfigDict(extra="allow")  # Allow unknown fields for flexibility


# ============================================================================
# Parsed/Structured Events
# ============================================================================


class SwapEvent(BaseModel):
    """Parsed swap/trade event."""

    timestamp: int
    signature: str
    mint: str
    
    swap_type: Literal["buy", "sell"]
    trader: str
    token_amount: float
    sol_amount: float
    price: float
    
    model_config = ConfigDict(extra="allow")


class TransferEvent(BaseModel):
    """Parsed transfer event."""

    timestamp: int
    signature: str
    mint: str
    
    from_address: str
    to_address: str
    amount: float
    
    model_config = ConfigDict(extra="allow")


class TokenCreatedEvent(BaseModel):
    """Parsed token creation event."""

    timestamp: int
    signature: str
    mint: str
    
    creator: str
    name: str
    symbol: str
    decimals: int
    
    model_config = ConfigDict(extra="allow")


class ParsedEvent(BaseModel):
    """Fully parsed and validated event from Pump.fun replay stream."""

    # Temporal markers (CRITICAL for bundle detection)
    timestamp: int = Field(..., description="Event timestamp in milliseconds (UTC)")
    local_timestamp: Optional[int] = Field(
        None, description="Timestamp when received by replay server (Frankfurt)"
    )

    # Identification
    signature: str = Field(..., description="Transaction signature (unique ID)")
    
    # Token context (CRITICAL for bundle detection)
    mint: str = Field(..., description="Primary token mint for this event")
    
    # Event classification
    event_type: Literal[
        "swap",
        "transfer",
        "token_created",
        "burn",
        "freeze",
        "thaw",
        "liquidity_added",
        "other",
    ]

    # Specialized data by type
    swap: Optional[SwapEvent] = None
    transfer: Optional[TransferEvent] = None
    token_created: Optional[TokenCreatedEvent] = None
    
    # Processing metadata
    error: Optional[str] = None
    raw_event: Optional[dict[str, Any]] = None

    model_config = ConfigDict(extra="allow")

    def is_valid(self) -> bool:
        """Check if event parsed successfully."""
        return self.error is None


# ============================================================================
# Bundle-Related Models
# ============================================================================


class EventBundle(BaseModel):
    """A detected Jito bundle - atomic group of transactions on same token within ~3ms."""

    bundle_id: str = Field(..., description="Generated bundle identifier")
    mint: str = Field(..., description="Token mint (all events in bundle)")
    timestamp: int = Field(..., description="Bundle start timestamp (earliest event)")
    end_timestamp: int = Field(..., description="Bundle end timestamp (latest event)")
    duration_ms: int = Field(..., description="Bundle duration in milliseconds")
    event_count: int = Field(..., description="Number of events in bundle")
    event_signatures: list[str] = Field(..., description="Signatures of all events in bundle")
    events: list[ParsedEvent] = Field(..., description="All events in bundle")

    @property
    def is_atomic(self) -> bool:
        """Check if bundle is within atomicity threshold (~3ms)."""
        return self.duration_ms <= 3


class EventBatch(BaseModel):
    """A batch of parsed events (e.g., from one hour of replay)."""

    file_path: str = Field(..., description="Source file path")
    event_count: int = Field(..., description="Number of events in batch")
    start_timestamp: int = Field(..., description="Earliest timestamp in batch")
    end_timestamp: int = Field(..., description="Latest timestamp in batch")
    parsing_errors: int = Field(default=0, description="Number of parsing errors")
    
    events: list[ParsedEvent] = Field(..., description="Parsed events (both valid and errored)")
    bundles: Optional[list[EventBundle]] = Field(
        None, description="Detected Jito bundles (if bundle detection enabled)"
    )

    @property
    def success_rate(self) -> float:
        """Calculate parsing success rate."""
        if self.event_count == 0:
            return 0.0
        return (self.event_count - self.parsing_errors) / self.event_count
