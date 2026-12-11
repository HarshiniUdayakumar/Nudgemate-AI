
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Literal, Optional


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: Optional[str] = None

    priority: Literal["low", "medium", "high"] = "medium"

    status: Literal[
        "pending",
        "in_progress",
        "completed"
    ] = "pending"

    category: Optional[str] = None
    due_date: Optional[datetime] = None

    estimated_duration: Optional[int] = Field(
        default=None,
        gt=0
    )
    scheduled_start: Optional[datetime] = None
    scheduled_end: Optional[datetime] = None

class TaskUpdate(BaseModel):
    title: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=150
    )

    description: Optional[str] = None
    priority: Optional[Literal["low", "medium", "high"]] = None

    status: Optional[
        Literal["pending", "in_progress", "completed"]
    ] = None

    category: Optional[str] = None
    due_date: Optional[datetime] = None

    estimated_duration: Optional[int] = Field(
        default=None,
        gt=0
    )
    scheduled_start: Optional[datetime] = None
    scheduled_end: Optional[datetime] = None


class SchedulingCheckRequest(BaseModel):
    scheduled_start: datetime
    scheduled_end: datetime



class ReminderUpdate(BaseModel):
    enabled: bool


class TaskExtractionRequest(BaseModel):
    message: str = Field(
        min_length=3,
        max_length=1000
    )


class TaskExtractionResponse(BaseModel):
    title: str
    due_date: Optional[str] = None
    category: Optional[str] = None

    estimated_duration_minutes: Optional[int] = Field(
        default=None,
        gt=0
    )

    priority: Literal["low", "medium", "high"] = "medium"

class LocationReminderCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    place_query: Optional[str] = Field(default=None, max_length=200)
    saved_place_id: Optional[str] = None
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    radius_meters: int = Field(default=150, ge=20, le=5000)
    trigger: Literal["enter", "exit"] = "enter"


class LocationCheckRequest(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class SavedPlaceCreate(BaseModel):
    label: str = Field(min_length=1, max_length=50)  # e.g., "Home", "College"
    place_query: Optional[str] = Field(default=None, max_length=200)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)