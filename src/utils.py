"""Common utilities for pump-ml."""

import gzip
import json
from pathlib import Path
from typing import Any, Iterator

import zstandard as zstd


def decompress_zstd(input_path: Path, output_path: Path | None = None) -> bytes:
    """
    Decompress a zstandard-compressed file.

    Args:
        input_path: Path to .zst file
        output_path: Optional path to write decompressed data

    Returns:
        Decompressed bytes
    """
    dctx = zstd.ZstdDecompressor()
    with open(input_path, "rb") as f:
        data = dctx.decompress(f.read())

    if output_path:
        with open(output_path, "wb") as f:
            f.write(data)

    return data


def read_jsonl_stream(path: Path) -> Iterator[dict[str, Any]]:
    """
    Stream JSON lines from a file (handles both plain and gzip compressed).

    Args:
        path: Path to JSONL file or JSONL.gz

    Yields:
        Parsed JSON objects
    """
    if path.suffix == ".gz":
        with gzip.open(path, "rt") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)
    else:
        with open(path, "r") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)


def write_jsonl(path: Path, data: list[dict[str, Any]]) -> None:
    """
    Write data as JSON lines.

    Args:
        path: Output path
        data: List of dictionaries
    """
    with open(path, "w") as f:
        for item in data:
            f.write(json.dumps(item) + "\n")


def get_token_age_ms(token_launch_ms: int, current_time_ms: int) -> int:
    """
    Get token age in milliseconds.

    Args:
        token_launch_ms: Token launch timestamp in ms
        current_time_ms: Current timestamp in ms

    Returns:
        Age in milliseconds
    """
    return max(0, current_time_ms - token_launch_ms)


def batch_iterator(iterable: list[Any], batch_size: int) -> Iterator[list[Any]]:
    """
    Iterate over a list in batches.

    Args:
        iterable: List to batch
        batch_size: Size of each batch

    Yields:
        Batches of items
    """
    for i in range(0, len(iterable), batch_size):
        yield iterable[i : i + batch_size]
