"""
Pydantic v2 schemas for the universal signal envelope and API structures.
"""

from typing import Any, Optional, Literal
from datetime import datetime
from pydantic import BaseModel, Field

SignalStatus = Literal["OK", "STALE", "MISSING", "FAILED", "USER_PROVIDED"]

class SignalEnvelope(BaseModel):
    """
    Unified provenance envelope for every external signal.
    Guarantees no fake data and clear lineage.
    """
    value: Optional[Any] = None
    source: str = Field(..., description="E.g., TMDB, Google Trends, YouTube, Wikipedia, User")
    collected_at: str = Field(default_factory=lambda: datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"))
    measurement_period: str = Field(default="90d", description="E.g., 7d, 30d, 90d, lifetime")
    geo_scope: str = Field(default="GLOBAL", description="E.g., US, GLOBAL, IN")
    status: SignalStatus = Field(default="OK")
    ttl_seconds: int = Field(default=86400)

    @classmethod
    def missing(cls, source: str, reason: str = "Data unavailable") -> "SignalEnvelope":
        return cls(
            value=None,
            source=source,
            status="MISSING",
            measurement_period="N/A",
            geo_scope="GLOBAL",
            ttl_seconds=3600
        )

    @classmethod
    def user_provided(cls, value: Any, source: str = "User Input") -> "SignalEnvelope":
        return cls(
            value=value,
            source=source,
            status="USER_PROVIDED",
            measurement_period="manual",
            geo_scope="USER",
            ttl_seconds=0
        )
