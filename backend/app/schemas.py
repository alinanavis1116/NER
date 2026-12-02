"""Request bodies (Pydantic)."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

Priority = Literal["critical", "high", "normal", "low"]
Cargo = Literal["medicines", "food", "agricultural", "construction"]


class PlanRequest(BaseModel):
    origin: str = Field(min_length=2, max_length=8)
    destination: str = Field(min_length=2, max_length=8)
    priority: Priority = "normal"
    emergency: bool = False


class DispatchRequest(BaseModel):
    plate: str = Field(min_length=4, max_length=24)
    driver: str = Field(default="", max_length=80)
    cargo_type: Cargo
    priority: Priority = "normal"
    origin: str = Field(min_length=2, max_length=8)
    destination: str = Field(min_length=2, max_length=8)


class RerouteRequest(BaseModel):
    choice: int = Field(default=0, ge=0, le=5)


class GpsPing(BaseModel):
    plate: str = Field(min_length=4, max_length=24)
    lng: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    speed_kmph: Optional[float] = Field(default=None, ge=0, le=200)
    timestamp: Optional[datetime] = None


class ClassifyRequest(BaseModel):
    text: str = Field(min_length=3, max_length=1000)
