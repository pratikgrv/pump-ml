"""Batch feature extraction from event Parquet files."""

import argparse
import sys
from pathlib import Path
from typing import List, Dict

import polars as pl
from src.features.base import TokenFeatureSet, WindowFeatures
from src.features.metrics import FeatureCalculator
from src.parsing.parser import EventParser
from src.logger import get_logger
from src.config import Config

logger = get_logger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Extract features from parsed event Parquet files"
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Input .parquet event file",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output .parquet feature file",
    )
    parser.add_argument(
        "--windows",
        type=int,
        nargs="+",
        default=[60, 300, 900],
        help="Feature windows in seconds (default: 60, 300, 900)",
    )
    return parser.parse_args()


def extract_features_for_token(
    mint: str, 
    events_df: pl.DataFrame, 
    windows: List[int]
) -> Dict[str, object]:
    """Extract multi-window features for a single token."""
    # Convert Polars rows to ParsedEvent objects (simplified)
    # Note: In a production system, we'd avoid this conversion for speed
    # but for now we reuse the existing calculator logic.
    
    # Sort events by timestamp
    events_df = events_df.sort("timestamp")
    first_ts = events_df["timestamp"][0]
    
    feature_set = TokenFeatureSet(mint=mint, first_seen_ts=first_ts)
    
    # We need to simulate ParsedEvent objects for the calculator
    # or update the calculator to work with Polars directly.
    # Let's do a lightweight conversion.
    from src.parsing.schemas import ParsedEvent, SwapEvent, TransferEvent
    
    parsed_events = []
    for row in events_df.to_dicts():
        event = ParsedEvent(
            timestamp=row["timestamp"],
            signature=row["signature"],
            mint=row["mint"],
            event_type=row["event_type"],
            raw_event={"txSigner": row.get("trader")} # Mock raw_event for wallet tracking
        )
        if row["event_type"] == "swap" and row.get("swap_type"):
            event.swap = SwapEvent(
                timestamp=row["timestamp"],
                signature=row["signature"],
                mint=row["mint"],
                swap_type=row["swap_type"],
                trader=row.get("trader", "unknown"),
                token_amount=row.get("token_amount", 0.0),
                sol_amount=row.get("sol_amount", 0.0),
                price=row.get("price", 0.0)
            )
        elif row["event_type"] == "transfer" and row.get("from_address"):
            event.transfer = TransferEvent(
                timestamp=row["timestamp"],
                signature=row["signature"],
                mint=row["mint"],
                from_address=row.get("from_address", "unknown"),
                to_address=row.get("to_address", "unknown"),
                amount=row.get("amount", 0.0)
            )
        elif row["event_type"] == "token_created" and row.get("creator"):
            from src.parsing.schemas import TokenCreatedEvent
            event.token_created = TokenCreatedEvent(
                timestamp=row["timestamp"],
                signature=row["signature"],
                mint=row["mint"],
                creator=row.get("creator", "unknown"),
                name=row.get("name", ""),
                symbol=row.get("symbol", ""),
                decimals=row.get("decimals", 9)
            )
        parsed_events.append(event)

    for window_sec in windows:
        cutoff = first_ts + (window_sec * 1000)
        window_events = [e for e in parsed_events if e.timestamp <= cutoff]
        
        feature_set.windows[str(window_sec)] = FeatureCalculator.calculate_window_features(
            window_events, window_sec
        )
        
    return feature_set.to_flat_dict()


def main():
    args = parse_args()
    
    if not args.input.exists():
        logger.error(f"Input file not found: {args.input}")
        sys.exit(1)
        
    logger.info(f"Loading events from {args.input}...")
    df = pl.read_parquet(args.input)
    
    # Filter for valid tokens (must have at least one event)
    mints = df["mint"].unique().to_list()
    logger.info(f"Found {len(mints)} unique tokens.")
    
    features_data = []
    
    # Group by mint and process
    # For very large datasets, we should use Polars' group_by apply
    # but for a single hour this is fine.
    processed = 0
    for mint in mints:
        if mint == "unknown": continue
        
        token_events = df.filter(pl.col("mint") == mint)
        features = extract_features_for_token(mint, token_events, args.windows)
        features_data.append(features)
        
        processed += 1
        if processed % 100 == 0:
            logger.info(f"Processed {processed}/{len(mints)} tokens...")

    if not features_data:
        logger.warning("No features extracted.")
        return

    # Save to Parquet
    features_df = pl.DataFrame(features_data)
    
    output_path = args.output
    if not output_path:
        output_path = Config.DATA_FEATURES / f"features_{args.input.stem}.parquet"
        
    output_path.parent.mkdir(parents=True, exist_ok=True)
    features_df.write_parquet(output_path)
    
    logger.info(f"Successfully extracted features for {len(features_data)} tokens to {output_path}")


if __name__ == "__main__":
    main()
