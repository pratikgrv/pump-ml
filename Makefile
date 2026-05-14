.PHONY: install test lint format type-check clean help backtest train inference

help:
	@echo "pump-ml development commands:"
	@echo "  make install      - Install dependencies"
	@echo "  make test         - Run tests"
	@echo "  make lint         - Run linters (ruff)"
	@echo "  make format       - Format code (black)"
	@echo "  make type-check   - Type check with mypy"
	@echo "  make clean        - Remove build artifacts"
	@echo "  make backtest     - Run historical backtest"
	@echo "  make train        - Train baseline model"
	@echo "  make inference    - Start inference API"

install:
	poetry install

test:
	pytest tests/ -v --cov=src --cov-report=html

lint:
	ruff check src/ tests/

format:
	black src/ tests/
	ruff check --fix src/ tests/

type-check:
	mypy src/

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	rm -rf build/ dist/ htmlcov/

backtest:
	python -m src.backtest.runner

train:
	python -m src.training.train_xgboost

inference:
	uvicorn src.inference.api:app --reload --host 127.0.0.1 --port 8000
