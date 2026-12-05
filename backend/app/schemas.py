# These classes describe the data that the API accepts and sends back.
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# The data needed to create a device.
class DeviceIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    kind: str = "aircraft"


# A device as it is sent back, including the id the database gave it.
class DeviceOut(DeviceIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


# The data needed to add a reading.
class ReadingIn(BaseModel):
    sensor: str
    value: float


# A reading as it is sent back.
class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    device_id: int
    sensor: str
    value: float
    valid: bool
    time: datetime


# The limits for a sensor. A limit that is left out is not used.
class ThresholdIn(BaseModel):
    warn_high: float | None = None
    crit_high: float | None = None
    warn_low: float | None = None
    crit_low: float | None = None


# A threshold as it is sent back.
class ThresholdOut(ThresholdIn):
    model_config = ConfigDict(from_attributes=True)
    sensor: str


# An event as it is sent back.
class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    device_id: int
    sensor: str
    severity: str
    value: float
    message: str
    time: datetime
    resolved: bool


# The question that is sent to the assistant. A device id can be added so the assistant looks at that device's open events.
class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    device_id: int | None = None


# One manual page that was used to answer the question.
class SourceOut(BaseModel):
    page: int
    title: str
    score: float


# The assistant's answer and the pages it came from.
class AskOut(BaseModel):
    answer: str
    sources: list[SourceOut]
    used_language_model: bool


# A work order as it is sent back. The sources and the trace are lists, not text.
class WorkOrderOut(BaseModel):
    id: int
    device_id: int
    title: str
    description: str
    severity: str
    status: str
    sources: list[str]
    trace: list[dict]
    created_time: datetime
    decided_time: datetime | None = None
