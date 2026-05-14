"""Unit tests for event schemas."""

import pytest
from src.parsing.schemas import (
    RawReplayEvent,
    ParsedEvent,
    EventBatch,
    EventBundle,
    SwapEvent,
    TransferEvent,
    TokenCreatedEvent,
)


class TestRawReplayEvent:
    """Test RawReplayEvent schema."""

    def test_minimal_raw_event(self):
        """Test creating minimal valid raw event."""
        event = RawReplayEvent(
            timestamp=1705276800000,
            signature="sig123",
            mint="HZ1JjwEjwQXt868jGkraXE87zKYVeoib4mVSstpump",
            event_type="swap",
        )
        assert event.timestamp == 1705276800000
        assert event.signature == "sig123"
        assert event.mint == "HZ1JjwEjwQXt868jGkraXE87zKYVeoib4mVSstpump"
        assert event.event_type == "swap"
        assert event.data == {}

    def test_raw_event_with_data(self):
        """Test raw event with data payload."""
        event = RawReplayEvent(
            timestamp=1705276800000,
            signature="sig123",
            mint="mint123",
            event_type="swap",
            data={"amount": 1000, "trader": "wallet1"},
        )
        assert event.data["amount"] == 1000
        assert event.data["trader"] == "wallet1"

    def test_raw_event_with_local_timestamp(self):
        """Test raw event with local_timestamp field."""
        event = RawReplayEvent(
            timestamp=1705276800000,
            local_timestamp=1705276800050,
            signature="sig123",
            mint="mint123",
            event_type="swap",
        )
        assert event.local_timestamp == 1705276800050


class TestSwapEvent:
    """Test SwapEvent schema."""

    def test_buy_swap_event(self):
        """Test creating a buy swap event."""
        swap = SwapEvent(
            timestamp=1705276800000,
            signature="sig123",
            mint="mint123",
            swap_type="buy",
            trader="wallet1",
            token_amount=1000000,
            sol_amount=5000000,
            price=0.005,
        )
        assert swap.swap_type == "buy"
        assert swap.trader == "wallet1"
        assert swap.token_amount == 1000000

    def test_sell_swap_event(self):
        """Test creating a sell swap event."""
        swap = SwapEvent(
            timestamp=1705276800000,
            signature="sig123",
            mint="mint123",
            swap_type="sell",
            trader="wallet2",
            token_amount=500000,
            sol_amount=2500000,
            price=0.005,
        )
        assert swap.swap_type == "sell"
        assert swap.trader == "wallet2"


class TestTransferEvent:
    """Test TransferEvent schema."""

    def test_transfer_event(self):
        """Test creating a transfer event."""
        transfer = TransferEvent(
            timestamp=1705276800001,
            signature="sig123",
            mint="mint123",
            from_address="wallet1",
            to_address="wallet2",
            amount=500000,
        )
        assert transfer.from_address == "wallet1"
        assert transfer.to_address == "wallet2"
        assert transfer.amount == 500000


class TestTokenCreatedEvent:
    """Test TokenCreatedEvent schema."""

    def test_token_created_event(self):
        """Test creating a token creation event."""
        event = TokenCreatedEvent(
            timestamp=1705276799000,
            signature="sig123",
            mint="mint123",
            creator="creator_wallet",
            name="TestToken",
            symbol="TEST",
            decimals=9,
        )
        assert event.creator == "creator_wallet"
        assert event.name == "TestToken"
        assert event.symbol == "TEST"
        assert event.decimals == 9


class TestParsedEvent:
    """Test ParsedEvent schema."""

    def test_valid_parsed_event(self):
        """Test valid parsed event."""
        event = ParsedEvent(
            timestamp=1705276800000,
            signature="sig123",
            mint="mint123",
            event_type="swap",
            swap=SwapEvent(
                timestamp=1705276800000,
                signature="sig123",
                mint="mint123",
                swap_type="buy",
                trader="wallet1",
                token_amount=1000000,
                sol_amount=5000000,
                price=0.005,
            ),
        )
        assert event.is_valid()
        assert event.event_type == "swap"
        assert event.swap is not None

    def test_parsed_event_with_error(self):
        """Test parsed event with error."""
        event = ParsedEvent(
            timestamp=1705276800000,
            signature="sig123",
            mint="mint123",
            event_type="other",
            error="Parse failed",
        )
        assert not event.is_valid()
        assert event.error == "Parse failed"

    def test_parsed_event_with_local_timestamp(self):
        """Test parsed event with local_timestamp."""
        event = ParsedEvent(
            timestamp=1705276800000,
            local_timestamp=1705276800050,
            signature="sig123",
            mint="mint123",
            event_type="swap",
        )
        assert event.local_timestamp == 1705276800050


class TestEventBatch:
    """Test EventBatch schema."""

    def test_event_batch_empty(self):
        """Test creating empty batch."""
        batch = EventBatch(
            file_path="test.jsonl.zst",
            event_count=0,
            start_timestamp=0,
            end_timestamp=0,
            parsing_errors=0,
            events=[],
        )
        assert batch.success_rate == 0.0

    def test_event_batch_with_events(self):
        """Test batch with events."""
        event = ParsedEvent(
            timestamp=1705276800000,
            signature="sig123",
            mint="mint123",
            event_type="swap",
        )
        batch = EventBatch(
            file_path="test.jsonl.zst",
            event_count=1,
            start_timestamp=1705276800000,
            end_timestamp=1705276800000,
            parsing_errors=0,
            events=[event],
        )
        assert batch.success_rate == 1.0
        assert batch.event_count == 1

    def test_event_batch_with_errors(self):
        """Test batch with parsing errors."""
        event1 = ParsedEvent(
            timestamp=1705276800000,
            signature="sig1",
            mint="mint1",
            event_type="swap",
        )
        event2 = ParsedEvent(
            timestamp=1705276800001,
            signature="sig2",
            mint="mint2",
            event_type="other",
            error="Parse failed",
        )
        batch = EventBatch(
            file_path="test.jsonl.zst",
            event_count=2,
            start_timestamp=1705276800000,
            end_timestamp=1705276800001,
            parsing_errors=1,
            events=[event1, event2],
        )
        assert batch.success_rate == pytest.approx(0.5)
