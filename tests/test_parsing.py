"""Tests for parsing module."""

import pytest
from datetime import datetime

from src.parsing.parser import EventParser
from src.parsing.bundle_detector import BundleDetector, is_bundled_with_previous
from src.parsing.schemas import ParsedEvent, EventBundle


class TestEventParser:
    """Test suite for EventParser."""

    @pytest.fixture
    def parser(self) -> EventParser:
        """Create parser instance."""
        return EventParser(detect_bundles=False)

    @pytest.fixture
    def parser_with_bundles(self) -> EventParser:
        """Create parser with bundle detection."""
        return EventParser(detect_bundles=True, bundle_threshold_ms=3)

    @pytest.fixture
    def sample_swap_event(self) -> dict:
        """Sample swap event."""
        return {
            "timestamp": 1705276800000,
            "signature": "abc123swap1",
            "mint": "HZ1JjwEjwQXt868jGkraXE87zKYVeoib4mVSstpump",
            "event_type": "swap",
            "data": {
                "swap_type": "buy",
                "trader": "wallet1",
                "token_amount": 1000000,
                "sol_amount": 5000000,
                "price": 0.005,
                "is_buy": True,
            },
        }

    @pytest.fixture
    def sample_transfer_event(self) -> dict:
        """Sample transfer event."""
        return {
            "timestamp": 1705276800001,
            "signature": "abc123transfer1",
            "mint": "HZ1JjwEjwQXt868jGkraXE87zKYVeoib4mVSstpump",
            "event_type": "transfer",
            "data": {
                "from": "wallet1",
                "to": "wallet2",
                "amount": 500000,
            },
        }

    @pytest.fixture
    def sample_token_created_event(self) -> dict:
        """Sample token creation event."""
        return {
            "timestamp": 1705276799000,
            "signature": "abc123create1",
            "mint": "HZ1JjwEjwQXt868jGkraXE87zKYVeoib4mVSstpump",
            "event_type": "token_created",
            "data": {
                "creator": "creator_wallet",
                "name": "TestToken",
                "symbol": "TEST",
                "decimals": 9,
            },
        }

    def test_parse_swap_event(self, parser, sample_swap_event):
        """Test parsing a swap event."""
        parsed = parser.parse_raw_event(sample_swap_event)

        assert parsed.event_type == "swap"
        assert parsed.is_valid()
        assert parsed.mint == "HZ1JjwEjwQXt868jGkraXE87zKYVeoib4mVSstpump"
        assert parsed.swap is not None
        assert parsed.swap.swap_type == "buy"
        assert parsed.swap.trader == "wallet1"

    def test_parse_transfer_event(self, parser, sample_transfer_event):
        """Test parsing a transfer event."""
        parsed = parser.parse_raw_event(sample_transfer_event)

        assert parsed.event_type == "transfer"
        assert parsed.is_valid()
        assert parsed.transfer is not None
        assert parsed.transfer.from_address == "wallet1"
        assert parsed.transfer.to_address == "wallet2"

    def test_parse_token_created_event(self, parser, sample_token_created_event):
        """Test parsing token creation event."""
        parsed = parser.parse_raw_event(sample_token_created_event)

        assert parsed.event_type == "token_created"
        assert parsed.is_valid()
        assert parsed.token_created is not None
        assert parsed.token_created.creator == "creator_wallet"
        assert parsed.token_created.name == "TestToken"

    def test_parse_missing_timestamp(self, parser):
        """Test error handling for missing timestamp."""
        event = {
            "signature": "sig123",
            "mint": "mint123",
            "event_type": "swap",
        }
        parsed = parser.parse_raw_event(event)

        assert not parsed.is_valid()
        assert "timestamp" in parsed.error.lower()

    def test_parse_missing_signature(self, parser):
        """Test error handling for missing signature."""
        event = {
            "timestamp": 1705276800000,
            "mint": "mint123",
            "event_type": "swap",
        }
        parsed = parser.parse_raw_event(event)

        assert not parsed.is_valid()
        assert "signature" in parsed.error.lower()

    def test_parse_missing_mint(self, parser):
        """Test error handling for missing mint."""
        event = {
            "timestamp": 1705276800000,
            "signature": "sig123",
            "event_type": "swap",
        }
        parsed = parser.parse_raw_event(event)

        assert not parsed.is_valid()
        assert "mint" in parsed.error.lower()

    def test_parse_unknown_event_type(self, parser):
        """Test handling of unknown event type."""
        event = {
            "timestamp": 1705276800000,
            "signature": "sig123",
            "mint": "mint123",
            "event_type": "unknown_event_type",
        }
        parsed = parser.parse_raw_event(event)

        assert parsed.is_valid()
        assert parsed.event_type == "other"

    def test_parse_batch_empty(self, parser):
        """Test parsing empty batch."""
        batch = parser.parse_batch([])

        assert batch.event_count == 0
        assert batch.parsing_errors == 0
        assert batch.success_rate == 0.0

    def test_parse_batch_mixed(
        self,
        parser,
        sample_swap_event,
        sample_transfer_event,
        sample_token_created_event,
    ):
        """Test parsing batch with multiple event types."""
        events = [
            sample_swap_event,
            sample_transfer_event,
            sample_token_created_event,
        ]
        batch = parser.parse_batch(events, file_path="test.jsonl.zst")

        assert batch.event_count == 3
        assert batch.parsing_errors == 0
        assert batch.success_rate == 1.0
        assert len(batch.events) == 3

    def test_parse_batch_with_errors(self, parser, sample_swap_event):
        """Test batch with some invalid events."""
        events = [
            sample_swap_event,
            {"signature": "missing_required_fields"},
            sample_swap_event,
        ]
        batch = parser.parse_batch(events)

        assert batch.event_count == 3
        assert batch.parsing_errors == 1
        assert batch.success_rate == pytest.approx(2.0 / 3.0)

    def test_parse_stream(self, parser, sample_swap_event):
        """Test streaming parse."""
        def event_generator():
            yield sample_swap_event
            yield sample_swap_event

        parsed_events = list(parser.parse_stream(event_generator()))

        assert len(parsed_events) == 2
        assert all(e.is_valid() for e in parsed_events)

    def test_parse_batch_with_bundle_detection(
        self,
        parser_with_bundles,
        sample_swap_event,
    ):
        """Test batch parsing with bundle detection."""
        # Create events on same token within 3ms
        events = [
            sample_swap_event,
            {
                **sample_swap_event,
                "signature": "sig2",
                "timestamp": sample_swap_event["timestamp"] + 2,  # 2ms later
            },
            {
                **sample_swap_event,
                "signature": "sig3",
                "timestamp": sample_swap_event["timestamp"] + 10,  # 10ms later - new bundle
            },
        ]

        batch = parser_with_bundles.parse_batch(events)

        assert batch.bundles is not None
        assert len(batch.bundles) == 2  # Should detect 2 bundles


class TestBundleDetector:
    """Test suite for BundleDetector."""

    @pytest.fixture
    def detector(self) -> BundleDetector:
        """Create detector instance."""
        return BundleDetector(bundle_threshold_ms=3)

    def _create_event(
        self,
        timestamp: int,
        signature: str,
        mint: str = "mint1",
    ) -> ParsedEvent:
        """Helper to create a test event."""
        return ParsedEvent(
            timestamp=timestamp,
            signature=signature,
            mint=mint,
            event_type="swap",
        )

    def test_detect_single_event(self, detector):
        """Test bundle detection with single event."""
        events = [self._create_event(1000, "sig1")]
        bundles = detector.detect_bundles(events)

        assert len(bundles) == 1
        assert bundles[0].event_count == 1
        assert bundles[0].is_atomic

    def test_detect_bundled_events_same_mint(self, detector):
        """Test detecting events bundled on same token."""
        events = [
            self._create_event(1000, "sig1", "mint1"),
            self._create_event(1001, "sig2", "mint1"),  # 1ms later, same mint
            self._create_event(1002, "sig3", "mint1"),  # 2ms later, same mint
        ]
        bundles = detector.detect_bundles(events)

        assert len(bundles) == 1
        assert bundles[0].event_count == 3
        assert bundles[0].is_atomic
        assert bundles[0].duration_ms == 2

    def test_detect_separate_bundles_different_mint(self, detector):
        """Test that different tokens create separate bundles."""
        events = [
            self._create_event(1000, "sig1", "mint1"),
            self._create_event(1001, "sig2", "mint2"),  # Different token
        ]
        bundles = detector.detect_bundles(events)

        assert len(bundles) == 2
        assert bundles[0].mint == "mint1"
        assert bundles[1].mint == "mint2"

    def test_detect_separate_bundles_time_gap(self, detector):
        """Test that time gaps create separate bundles."""
        events = [
            self._create_event(1000, "sig1", "mint1"),
            self._create_event(1001, "sig2", "mint1"),
            self._create_event(1010, "sig3", "mint1"),  # 9ms gap - new bundle
        ]
        bundles = detector.detect_bundles(events)

        assert len(bundles) == 2
        assert bundles[0].event_count == 2
        assert bundles[1].event_count == 1

    def test_bundle_at_threshold(self, detector):
        """Test bundle detection at exact threshold."""
        events = [
            self._create_event(1000, "sig1", "mint1"),
            self._create_event(1003, "sig2", "mint1"),  # Exactly 3ms
        ]
        bundles = detector.detect_bundles(events)

        assert len(bundles) == 1
        assert bundles[0].event_count == 2

    def test_bundle_above_threshold(self, detector):
        """Test bundle detection above threshold."""
        events = [
            self._create_event(1000, "sig1", "mint1"),
            self._create_event(1004, "sig2", "mint1"),  # 4ms - exceeds threshold
        ]
        bundles = detector.detect_bundles(events)

        assert len(bundles) == 2
        assert bundles[0].event_count == 1
        assert bundles[1].event_count == 1

    def test_bundle_deterministic_id(self, detector):
        """Test that bundle ID is deterministic."""
        events1 = [
            self._create_event(1000, "sig1", "mint1"),
            self._create_event(1001, "sig2", "mint1"),
        ]
        events2 = [
            self._create_event(1000, "sig1", "mint1"),
            self._create_event(1001, "sig2", "mint1"),
        ]

        bundles1 = detector.detect_bundles(events1)
        bundles2 = detector.detect_bundles(events2)

        assert bundles1[0].bundle_id == bundles2[0].bundle_id

    def test_stream_bundles(self, detector):
        """Test streaming bundle detection."""
        def event_generator():
            yield self._create_event(1000, "sig1", "mint1")
            yield self._create_event(1001, "sig2", "mint1")
            yield self._create_event(1010, "sig3", "mint1")

        bundles = list(detector.stream_bundles(event_generator()))

        assert len(bundles) == 2


class TestBundleHelper:
    """Test suite for bundle helper functions."""

    def test_is_bundled_with_previous_true(self):
        """Test bundled event detection."""
        event1 = ParsedEvent(
            timestamp=1000,
            signature="sig1",
            mint="mint1",
            event_type="swap",
        )
        event2 = ParsedEvent(
            timestamp=1002,
            signature="sig2",
            mint="mint1",
            event_type="swap",
        )

        assert is_bundled_with_previous(event2, event1, threshold_ms=3)

    def test_is_bundled_with_previous_false_different_token(self):
        """Test non-bundled event (different token)."""
        event1 = ParsedEvent(
            timestamp=1000,
            signature="sig1",
            mint="mint1",
            event_type="swap",
        )
        event2 = ParsedEvent(
            timestamp=1002,
            signature="sig2",
            mint="mint2",
            event_type="swap",
        )

        assert not is_bundled_with_previous(event2, event1, threshold_ms=3)

    def test_is_bundled_with_previous_false_time_gap(self):
        """Test non-bundled event (time gap)."""
        event1 = ParsedEvent(
            timestamp=1000,
            signature="sig1",
            mint="mint1",
            event_type="swap",
        )
        event2 = ParsedEvent(
            timestamp=1010,
            signature="sig2",
            mint="mint1",
            event_type="swap",
        )

        assert not is_bundled_with_previous(event2, event1, threshold_ms=3)
