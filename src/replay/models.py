"""Replay engine models for token state and replay results."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from src.parsing.schemas import EventBundle, ParsedEvent


@dataclass
class TokenState:
    """State for a single token during replay."""

    mint: str
    first_seen_ts: Optional[int] = None
    last_seen_ts: Optional[int] = None
    tx_count: int = 0
    swap_count: int = 0
    transfer_count: int = 0
    volume: float = 0.0
    cumulative_buy_volume: float = 0.0
    cumulative_sell_volume: float = 0.0
    last_price: Optional[float] = None
    event_signatures: List[str] = field(default_factory=list)

    def apply_event(self, event: ParsedEvent) -> None:
        """Apply a replay event to this token state."""
        if self.first_seen_ts is None:
            self.first_seen_ts = event.timestamp

        self.last_seen_ts = event.timestamp
        self.tx_count += 1
        self.event_signatures.append(event.signature)

        if event.event_type == "swap" and event.swap is not None:
            self.swap_count += 1
            self.volume += event.swap.token_amount
            self.last_price = event.swap.price
            if event.swap.swap_type == "buy":
                self.cumulative_buy_volume += event.swap.token_amount
            else:
                self.cumulative_sell_volume += event.swap.token_amount

        elif event.event_type == "transfer" and event.transfer is not None:
            self.transfer_count += 1
            self.volume += event.transfer.amount

    def snapshot(self) -> Dict[str, object]:
        """Return a serializable snapshot of the token state."""
        return {
            "mint": self.mint,
            "first_seen_ts": self.first_seen_ts,
            "last_seen_ts": self.last_seen_ts,
            "tx_count": self.tx_count,
            "swap_count": self.swap_count,
            "transfer_count": self.transfer_count,
            "volume": self.volume,
            "cumulative_buy_volume": self.cumulative_buy_volume,
            "cumulative_sell_volume": self.cumulative_sell_volume,
            "last_price": self.last_price,
        }


@dataclass
class ReplayStep:
    """Single step in a replay timeline."""

    timestamp: int
    mint: str
    event_count: int
    bundle_id: Optional[str]
    events: List[ParsedEvent]
    state_after: Dict[str, object]


@dataclass
class ReplayResult:
    """Outcome of a replay run."""

    processed_events: int
    processed_bundles: int
    skipped_events: int
    token_states: Dict[str, TokenState]
    timeline: List[ReplayStep]

    def summary(self) -> Dict[str, object]:
        """Return a lightweight summary of the replay."""
        return {
            "processed_events": self.processed_events,
            "processed_bundles": self.processed_bundles,
            "skipped_events": self.skipped_events,
            "token_count": len(self.token_states),
        }
