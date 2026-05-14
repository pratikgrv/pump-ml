# pump-ml: On-Chain ML Intelligence System

A probabilistic behavioral prediction engine for Pump.fun/Solana tokens using early on-chain activity.

## Project Goal

**NOT** a coin-picker. **IS** a behavioral analytics system that:

1. Ingests/replays on-chain events
2. Reconstructs token lifecycle
3. Extracts behavioral features
4. Scores token quality probabilistically

## Core Outputs

- `graduation_probability`: likelihood token will graduate (reach trading-pair threshold)
- `rug_probability`: likelihood of rug pull
- `momentum_score`: early momentum signal
- `expected_ath_multiple`: expected all-time-high multiple at graduation
- `confidence_score`: model confidence in prediction

## Core Principles

### 1. Avoid Data Leakage

Features only use information available **before prediction time**. No future ATH, holder counts, or volume.

### 2. Feature Engineering > Model Complexity

Start with XGBoost/LightGBM/CatBoost. No transformers or GNNs prematurely.

### 3. Deterministic Replay

System supports exact chronological event ordering for backtesting.

### 4. Clean Layer Separation

- Raw ingestion → Structured events → Feature generation → Training → Inference → Backtesting

### 5. Local-First Stack

```
Python + Polars + DuckDB + Parquet + FastAPI + XGBoost
```

## Project Structure

```
pump-ml/
├── data/
│   ├── raw/              # Immutable compressed archives
│   ├── parquet/          # Structured event storage
│   ├── features/         # Computed feature tables
│   └── models/           # Trained model artifacts
│
├── src/
│   ├── ingestion/        # Download/stream raw data
│   ├── parsing/          # Event schema + validation
│   ├── replay/           # Deterministic event replay engine
│   ├── features/         # Feature extraction pipeline
│   ├── labels/           # Label generation (graduation, rug, etc.)
│   ├── training/         # Model training loops
│   ├── inference/        # Real-time prediction API
│   └── backtest/         # Historical backtesting
│
├── notebooks/            # Exploratory analysis & prototyping
├── tests/                # Unit & integration tests
└── README.md
```

## Replay Data Source

Events come from:

```
https://replay.pumpapi.io/YYYY/MM/DD/HH.jsonl.zst
```

Properties:

- zstd compressed JSONL
- Chronological order
- Millisecond timestamps
- Single event per line

## Initial ML Targets

**Preferred labels (objective, measurable):**

- Graduated (0/1)
- Reached marketcap threshold
- Rugged within timeframe
- Survival duration
- ATH multiple

**Avoid:**

- Subjective labels ("good", "bad")

## Initial Feature Categories

1. **Token Features**: volume, tx count, liquidity, marketcap growth, buy/sell imbalance
2. **Wallet Features**: unique buyers, repeat buyers, smart wallet count, reputation scores
3. **Holder Distribution**: top holder %, entropy, whale concentration
4. **Temporal Features**: tx/sec acceleration, buyer growth slope, sell pressure timing
5. **Developer Features**: prior launches, prior rugs, wallet reuse, funding relationships

## Getting Started

### 1. Install Dependencies

```bash
poetry install
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your settings
```

### 3. Download Replay Data

```bash
python -m src.ingestion.download --date 2024-01-15
```

### 4. Parse & Structure Events

```bash
python -m src.parsing.parse_events --input data/raw/2024/01/15/00.jsonl.zst --output data/parquet/events.parquet
```

### 5. Run Replay & Extract Features

```bash
python -m src.replay.replay_events --events data/parquet/events.parquet --output data/features/first_5min.parquet
```

### 6. Train Baseline Model

```bash
python -m src.training.train_xgboost --features data/features/first_5min.parquet --labels data/parquet/labels.parquet --output data/models/baseline_xgb.pkl
```

### 7. Run Inference API

```bash
uvicorn src.inference.api:app --host 0.0.0.0 --port 8000
```

## Engineering Principles

- **Modular code**: Each layer has clear inputs/outputs
- **Type safety**: Use Pydantic schemas for all data boundaries
- **Deterministic**: Same input → same output always
- **Testable**: Unit tests for parsing, replay, features
- **Batch-first**: Prefer batch processing over streaming complexity initially
- **Replay-first**: Optimize for backtesting correctness before real-time

## Implementation Priority

1. Replay correctness
2. Structured parsing
3. Feature engineering
4. Labeling quality
5. Evaluation methodology
6. Model quality
7. Infrastructure scaling

## Bundle Handling (Jito)

Transactions within ~3ms on the same token should be treated as atomic bundles. The simulation engine must:

- Detect bundle boundaries
- Prevent trade insertion inside bundles
- Reflect bundle impact atomically

## Data Leakage Prevention Checklist

- [ ] Features don't use future prices
- [ ] Features don't use future holder counts
- [ ] Features don't use future volume
- [ ] Time-based train/test splits only (never random)
- [ ] Feature extraction respects prediction time cutoff

## Development

### Run Tests

```bash
pytest tests/ -v --cov=src
```

### Format Code

```bash
black src/ tests/
ruff check --fix src/ tests/
```

### Type Check

```bash
mypy src/
```

## Next Steps

1. **Ingestion**: Build downloader for replay archives
2. **Parsing**: Define event schema + validators
3. **Replay**: Implement deterministic event replay engine
4. **Features**: Design feature extraction for first-5-minute window
5. **Labels**: Define graduation, rug, ATH labels
6. **Baseline**: Train XGBoost on initial features
7. **Backtest**: Validate replay & feature generation

## License

MIT
