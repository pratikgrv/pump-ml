"""Base classes and schemas for feature extraction."""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class WindowFeatures(BaseModel):
    """Features for a specific time window."""
    
    window_seconds: int
    tx_count: int
    swap_count: int
    volume: float
    buy_volume: float
    sell_volume: float
    buy_count: int
    sell_count: int
    unique_wallets: int
    start_price: Optional[float] = None
    end_price: Optional[float] = None
    price_change_pct: float = 0.0
    volume_imbalance: float = 0.0


class TokenFeatureSet(BaseModel):
    """Complete feature set for a token across multiple windows."""
    
    mint: str
    first_seen_ts: int
    
    # Windows (e.g., "60": WindowFeatures, "300": WindowFeatures)
    windows: Dict[str, WindowFeatures] = Field(default_factory=dict)
    
    # Target label (optional, for training)
    graduated: Optional[bool] = None
    rug_pulled: Optional[bool] = None
    
    def to_flat_dict(self) -> Dict[str, object]:
        """Flatten features for Parquet/Polars storage."""
        flat = {
            "mint": self.mint,
            "first_seen_ts": self.first_seen_ts,
        }
        
        for name, window in self.windows.items():
            prefix = f"w{name}_"
            window_dict = window.model_dump()
            for k, v in window_dict.items():
                if k != "window_seconds":
                    flat[f"{prefix}{k}"] = v
                    
        return flat
