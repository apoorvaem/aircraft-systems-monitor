# Imports the column types used to describe each table.
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text

from .db import Base


# Returns the current time in UTC. It is used as the default time stored with readings and events.
def current_time():
    return datetime.now(timezone.utc)


# The Device class represents one simulated aircraft that sends in sensor readings.
class Device(Base):
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True)

    # Every device needs a different name.
    name = Column(String(80), unique=True)

    # Represents the type of device, which is an aircraft by default.
    kind = Column(String(40), default="aircraft")


# The Reading class represents one sensor value that was measured at one time.
class Reading(Base):
    __tablename__ = "readings"

    id = Column(Integer, primary_key=True)
    device_id = Column(Integer, ForeignKey("devices.id"), index=True)

    # The name of the sensor, such as engine_temp_c.
    sensor = Column(String(40), index=True)
    value = Column(Float)

    # False means the value was outside the sensor's possible range, so the sensor is probably faulty.
    valid = Column(Boolean, default=True)
    time = Column(DateTime(timezone=True), default=current_time, index=True)


# The Threshold class stores the warning and critical limits for one sensor.
# A limit is left empty if the sensor does not have that limit.
class Threshold(Base):
    __tablename__ = "thresholds"

    id = Column(Integer, primary_key=True)
    sensor = Column(String(40), unique=True)
    warn_high = Column(Float, nullable=True)
    crit_high = Column(Float, nullable=True)
    warn_low = Column(Float, nullable=True)
    crit_low = Column(Float, nullable=True)


# The CustomScenario class stores a scenario that a user made up. It does not need new code to be added.
# Each number is how much that sensor changes on every step, like the plus 2 on the engine temperature in the engine overheat problem.
class CustomScenario(Base):
    __tablename__ = "custom_scenarios"

    id = Column(Integer, primary_key=True)
    name = Column(String(60), unique=True)
    description = Column(String(200), default="")
    engine_temp_c = Column(Float, default=0)
    engine_rpm = Column(Float, default=0)
    fuel_level_pct = Column(Float, default=0)
    fuel_pressure_psi = Column(Float, default=0)
    bus_voltage_v = Column(Float, default=0)


# The Event class represents an alert that is created when a reading goes past a threshold.
class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True)
    device_id = Column(Integer, ForeignKey("devices.id"), index=True)
    sensor = Column(String(40))

    # Either "warning" or "critical".
    severity = Column(String(10))
    value = Column(Float)
    message = Column(String(200))
    time = Column(DateTime(timezone=True), default=current_time, index=True)

    # Becomes True once someone has dealt with the alert.
    resolved = Column(Boolean, default=False)


# The WorkOrder class represents a maintenance task that the agent drafted after looking at the open events.
# A work order starts as a "draft". It only counts once a person approves it, and a person can also reject it.
class WorkOrder(Base):
    __tablename__ = "work_orders"

    id = Column(Integer, primary_key=True)
    device_id = Column(Integer, ForeignKey("devices.id"), index=True)
    title = Column(String(200))
    description = Column(Text)

    # The highest severity of the events that the work order is about.
    severity = Column(String(10))

    # Either "draft", "approved" or "rejected".
    status = Column(String(10), default="draft", index=True)

    # The manual pages that the agent used, saved as text.
    sources = Column(Text)

    # A record of every tool the agent used, saved as JSON text, so a person can see how the agent got its answer.
    trace = Column(Text)

    created_time = Column(DateTime(timezone=True), default=current_time)
    decided_time = Column(DateTime(timezone=True), nullable=True)
