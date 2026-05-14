"""Core metric calculations for token features."""

from typing import List, Set
from src.parsing.schemas import ParsedEvent
from src.features.base import WindowFeatures


class FeatureCalculator:
    """Calculates metrics for a set of events within a time window."""

    @staticmethod
    def calculate_window_features(
        events: List[ParsedEvent], 
        window_seconds: int
    ) -> WindowFeatures:
        """
        Calculate features for a given list of events.
        Assumes events are already filtered for the specific window.
        """
        if not events:
            return WindowFeatures(
                window_seconds=window_seconds,
                tx_count=0,
                swap_count=0,
                volume=0.0,
                buy_volume=0.0,
                sell_volume=0.0,
                buy_count=0,
                sell_count=0,
                unique_wallets=0,
                price_change_pct=0.0,
                volume_imbalance=0.0,
            )

        tx_count = len(events)
        swap_count = 0
        volume = 0.0
        buy_volume = 0.0
        sell_volume = 0.0
        buy_count = 0
        sell_count = 0
        wallets: Set[str] = set()
        
        prices = []

        for event in events:
            # Wallet tracking (txSigner or from_address)
            if event.raw_event:
                signer = event.raw_event.get("txSigner")
                if signer:
                    wallets.add(signer)
            
            if event.event_type == "swap" and event.swap:
                swap_count += 1
                volume += event.swap.token_amount
                prices.append(event.swap.price)
                
                if event.swap.swap_type == "buy":
                    buy_count += 1
                    buy_volume += event.swap.token_amount
                else:
                    sell_count += 1
                    sell_volume += event.swap.token_amount
                    
            elif event.event_type == "transfer" and event.transfer:
                volume += event.transfer.amount

        # Price metrics
        start_price = prices[0] if prices else None
        end_price = prices[-1] if prices else None
        price_change_pct = 0.0
        if start_price and end_price and start_price > 0:
            price_change_pct = (end_price - start_price) / start_price * 100

        # Imbalance
        # Use (buy - sell) / (buy + sell) for a normalized score [-1, 1]
        volume_imbalance = 0.0
        if (buy_volume + sell_volume) > 0:
            volume_imbalance = (buy_volume - sell_volume) / (buy_volume + sell_volume)

        return WindowFeatures(
            window_seconds=window_seconds,
            tx_count=tx_count,
            swap_count=swap_count,
            volume=volume,
            buy_volume=buy_volume,
            sell_volume=sell_volume,
            buy_count=buy_count,
            sell_count=sell_count,
            unique_wallets=len(wallets),
            start_price=start_price,
            end_price=end_price,
            price_change_pct=price_change_pct,
            volume_imbalance=volume_imbalance,
        )
