"""Tests for replay engine."""

import pytest

from src.parsing.schemas import ParsedEvent, SwapEvent, TransferEvent
from src.replay.engine import ReplayEngine


class TestReplayEngine:
    """Replay engine behavior tests."""

    @pytest.fixture
    def engine(self) -> ReplayEngine:
        return ReplayEngine(detect_bundles=True, bundle_threshold_ms=3)

    def _make_swap_event(self, timestamp: int, signature: str, mint: str, swap_type: str):
        return ParsedEvent(
            timestamp=timestamp,
            signature=signature,
            mint=mint,
            event_type="swap",
            swap=SwapEvent(
                timestamp=timestamp,
                signature=signature,
                mint=mint,
                swap_type=swap_type,
                trader="wallet1",
                token_amount=1000,
                sol_amount=1000000,
                price=0.01,
            ),
        )

    def _make_transfer_event(self, timestamp: int, signature: str, mint: str):
        return ParsedEvent(
            timestamp=timestamp,
            signature=signature,
            mint=mint,
            event_type="transfer",
            transfer=TransferEvent(
                timestamp=timestamp,
                signature=signature,
                mint=mint,
                from_address="wallet1",
                to_address="wallet2",
                amount=500,
            ),
        )

    def test_replay_single_event(self, engine):
        event = self._make_swap_event(1000, "sig1", "mint1", "buy")
        result = engine.replay([event])

        assert result.processed_events == 1
        assert result.processed_bundles == 1
        assert result.skipped_events == 0
        assert result.token_states["mint1"].tx_count == 1
        assert result.token_states["mint1"].swap_count == 1
        assert result.token_states["mint1"].volume == 1000
        assert len(result.timeline) == 1
        assert result.timeline[0].bundle_id is not None

    def test_replay_bundle_atomicity(self, engine):
        events = [
            self._make_swap_event(1000, "sig1", "mint1", "buy"),
            self._make_swap_event(1001, "sig2", "mint1", "sell"),
            self._make_swap_event(1010, "sig3", "mint1", "buy"),
        ]
        result = engine.replay(events)

        assert result.processed_bundles == 2
        assert result.processed_events == 3
        assert len(result.timeline) == 2
        assert result.timeline[0].event_count == 2
        assert result.timeline[1].event_count == 1
        assert result.token_states["mint1"].tx_count == 3

    def test_replay_multiple_tokens(self, engine):
        events = [
            self._make_swap_event(1000, "sig1", "mint1", "buy"),
            self._make_swap_event(1001, "sig2", "mint2", "sell"),
        ]
        result = engine.replay(events)

        assert len(result.token_states) == 2
        assert result.processed_bundles == 2
        assert result.timeline[0].mint == "mint1"
        assert result.timeline[1].mint == "mint2"

    def test_replay_with_cutoff(self, engine):
        events = [
            self._make_swap_event(1000, "sig1", "mint1", "buy"),
            self._make_swap_event(2000, "sig2", "mint1", "sell"),
        ]
        result = engine.replay(events, max_minutes=0)

        assert result.processed_events == 1
        assert result.processed_bundles == 1
        assert result.token_states["mint1"].tx_count == 1

    def test_replay_skips_invalid_events(self, engine):
        valid_event = self._make_swap_event(1000, "sig1", "mint1", "buy")
        invalid_event = ParsedEvent(
            timestamp=1001,
            signature="sig2",
            mint="mint1",
            event_type="swap",
            error="bad",
        )
        result = engine.replay([valid_event, invalid_event])

        assert result.processed_events == 1
        assert result.skipped_events == 1
        assert result.token_states["mint1"].tx_count == 1
