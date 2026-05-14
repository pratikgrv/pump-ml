"""CLI tool to parse raw replay events and save as structured Parquet files."""

import argparse
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

import polars as pl
from src.ingestion.downloader import ReplayDataDownloader
from src.parsing.parser import EventParser
from src.logger import get_logger
from src.config import Config

logger = get_logger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Parse raw replay events to structured Parquet"
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Input .jsonl.zst file or directory containing them",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output .parquet file path. If input is a directory, this should be a directory too.",
    )
    parser.add_argument(
        "--detect-bundles",
        action="store_true",
        help="Enable Jito bundle detection",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite output if it exists",
    )
    return parser.parse_args()


def process_file(
    input_path: Path,
    output_path: Path,
    parser: EventParser,
    downloader: ReplayDataDownloader,
    force: bool = False,
):
    """Process a single raw file and save to Parquet."""
    if output_path.exists() and not force:
        logger.info(f"Output already exists, skipping: {output_path}")
        return

    logger.info(f"Parsing {input_path}...")
    
    events_data = []
    try:
        # Stream raw events and parse
        raw_stream = downloader.decompress_stream(input_path)
        
        parsed_count = 0
        error_count = 0
        
        for parsed_event in parser.parse_stream(raw_stream):
            parsed_count += 1
            
            if parsed_event.error:
                error_count += 1
                continue
                
            # Initialize flat structure with all possible columns for consistent schema
            event_dict = {
                "timestamp": parsed_event.timestamp,
                "local_timestamp": parsed_event.local_timestamp,
                "signature": parsed_event.signature,
                "mint": parsed_event.mint,
                "event_type": parsed_event.event_type,
                # Swap fields
                "swap_type": None,
                "trader": None,
                "token_amount": None,
                "sol_amount": None,
                "price": None,
                # Transfer fields
                "from_address": None,
                "to_address": None,
                "amount": None,
                # Creation fields
                "creator": None,
                "name": None,
                "symbol": None,
                "decimals": None,
            }
            
            # Add type-specific data
            if parsed_event.swap:
                event_dict.update({
                    "swap_type": parsed_event.swap.swap_type,
                    "trader": parsed_event.swap.trader,
                    "token_amount": float(parsed_event.swap.token_amount),
                    "sol_amount": float(parsed_event.swap.sol_amount),
                    "price": float(parsed_event.swap.price),
                })
            elif parsed_event.transfer:
                event_dict.update({
                    "from_address": parsed_event.transfer.from_address,
                    "to_address": parsed_event.transfer.to_address,
                    "amount": float(parsed_event.transfer.amount),
                })
            elif parsed_event.token_created:
                event_dict.update({
                    "creator": parsed_event.token_created.creator,
                    "name": parsed_event.token_created.name,
                    "symbol": parsed_event.token_created.symbol,
                    "decimals": int(parsed_event.token_created.decimals),
                })
                
            events_data.append(event_dict)
            
            if parsed_count % 50000 == 0:
                logger.info(f"Parsed {parsed_count} events...")

        if not events_data:
            logger.warning(f"No valid events found in {input_path}")
            return

        # Save to Parquet using Polars with explicit schema
        schema = {
            "timestamp": pl.Int64,
            "local_timestamp": pl.Int64,
            "signature": pl.String,
            "mint": pl.String,
            "event_type": pl.String,
            "swap_type": pl.String,
            "trader": pl.String,
            "token_amount": pl.Float64,
            "sol_amount": pl.Float64,
            "price": pl.Float64,
            "from_address": pl.String,
            "to_address": pl.String,
            "amount": pl.Float64,
            "creator": pl.String,
            "name": pl.String,
            "symbol": pl.String,
            "decimals": pl.Int64,
        }
        df = pl.DataFrame(events_data, schema=schema)
        
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        df.write_parquet(output_path)
        
        logger.info(
            f"Successfully parsed {parsed_count} events ({error_count} errors) "
            f"to {output_path}"
        )

    except Exception as e:
        logger.error(f"Failed to process {input_path}: {e}")


def main():
    args = parse_args()
    
    downloader = ReplayDataDownloader()
    parser = EventParser(detect_bundles=args.detect_bundles)
    
    input_path = args.input
    
    if input_path.is_file():
        if not args.output:
            # Default output path: replace .jsonl.zst with .parquet in data/parquet
            rel_path = input_path.relative_to(Config.DATA_RAW) if Config.DATA_RAW in input_path.parents else input_path.name
            output_path = Config.DATA_PARQUET / rel_path
            output_path = output_path.with_name(output_path.name.replace(".jsonl.zst", ".parquet"))
        else:
            output_path = args.output
            
        process_file(input_path, output_path, parser, downloader, args.force)
        
    elif input_path.is_dir():
        output_dir = args.output or Config.DATA_PARQUET
        
        # Find all .jsonl.zst files
        files = list(input_path.glob("**/*.jsonl.zst"))
        logger.info(f"Found {len(files)} files to process in {input_path}")
        
        for f in files:
            # Maintain directory structure in output
            rel_path = f.relative_to(input_path)
            target_path = output_dir / rel_path
            target_path = target_path.with_name(target_path.name.replace(".jsonl.zst", ".parquet"))
            
            process_file(f, target_path, parser, downloader, args.force)
    else:
        logger.error(f"Input path does not exist: {input_path}")
        sys.exit(1)


if __name__ == "__main__":
    main()
