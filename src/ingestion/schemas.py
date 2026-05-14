"""Event schema definitions for ingestion."""

from typing import Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class ReplayEvent(BaseModel):
    """Raw event from replay API.
    
    This is the minimal schema for raw events from the replay API.
    Full schema will be expanded after understanding data structure better.
    """

    timestamp: int = Field(..., description="Millisecond timestamp")
    event_type: str = Field(..., description="Type of event (swap, transfer, etc)")
    mint: str = Field(..., description="Token mint address")
    data: dict[str, Any] = Field(..., description="Event-specific data")

    model_config = ConfigDict(extra="allow")
