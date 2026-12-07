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


# The data needed to make a scenario. Each number is the change per step for one sensor.
class ScenarioIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=200)
    engine_temp_c: float = Field(default=0, ge=-100, le=100)
    engine_rpm: float = Field(default=0, ge=-2000, le=2000)
    fuel_level_pct: float = Field(default=0, ge=-20, le=20)
    fuel_pressure_psi: float = Field(default=0, ge=-50, le=50)
    bus_voltage_v: float = Field(default=0, ge=-10, le=10)


# A scenario as it is sent back. built_in is True for the four scenarios that come with the project.
class ScenarioOut(ScenarioIn):
    id: int | None = None
    built_in: bool = False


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


# The cause and the fix that the player picked in the game.
class GameAnswerIn(BaseModel):
    cause: str
    fix: str
