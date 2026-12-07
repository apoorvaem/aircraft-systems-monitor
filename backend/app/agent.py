# Imports json to save the trace as text and the database models and the manual search that the agent uses.
import json

from . import models
from .assistant import manual_search

# The words used to search the manual for each sensor.
# Searching with only the sensor name does not always find the right page, so each sensor has its own words.
SENSOR_SEARCH_WORDS = {
    "engine_temp_c": "engine temperature overheat",
    "engine_rpm": "engine speed rpm",
    "fuel_level_pct": "fuel level low",
    "fuel_pressure_psi": "fuel pressure loss",
    "bus_voltage_v": "electrical voltage power failure",
}


# The Agent class looks at the open events of a device, checks the manual and drafts a work order.
# It follows a fixed plan and uses small tools one at a time. It does not decide anything on its own.
# The work order is only a draft, because a person has to approve it before it counts.
class Agent:

    # Saves the database session and starts an empty record of the tools that were used.
    def __init__(self, db):
        self.db = db

        # Stores every tool the agent uses so that a person can check what it did.
        self.trace = []

    # Tool 1: finds the events of a device that are not resolved yet.
    def get_open_events(self, device_id):
        events = (
            self.db.query(models.Event)
            .filter(models.Event.device_id == device_id, models.Event.resolved == False)
            .order_by(models.Event.id)
            .all()
        )
        self.trace.append(
            {"tool": "get_open_events", "input": {"device_id": device_id}, "result": str(len(events)) + " open events"}
        )
        return events

    # Tool 2: finds the newest reading of one sensor on a device.
    def get_latest_reading(self, device_id, sensor_name):
        reading = (
            self.db.query(models.Reading)
            .filter(models.Reading.device_id == device_id, models.Reading.sensor == sensor_name)
            .order_by(models.Reading.id.desc())
            .first()
        )
        result = "no reading"
        if reading is not None:
            result = str(reading.value)
        self.trace.append({"tool": "get_latest_reading", "input": {"sensor": sensor_name}, "result": result})
        return reading

    # Tool 3: searches the manual and returns the best passage for the sensor.
    def search_manual(self, sensor_name):
        words = SENSOR_SEARCH_WORDS.get(sensor_name, sensor_name.replace("_", " "))
        passages = manual_search.search(words, top_count=1)
        result = "nothing found"
        if len(passages) > 0:
            result = "page " + str(passages[0]["page"]) + ": " + passages[0]["title"]
        self.trace.append({"tool": "search_manual", "input": {"words": words}, "result": result})
        if len(passages) == 0:
            return None
        return passages[0]

    # Runs the plan for one device and saves a draft work order. Returns None if there is nothing to do.
    def run(self, device):
        events = self.get_open_events(device.id)
        if len(events) == 0:
            return None

        # Collects each sensor that has an open event once, and remembers the worst severity of each.
        severity_by_sensor = {}
        for event in events:
            if severity_by_sensor.get(event.sensor) != "critical":
                severity_by_sensor[event.sensor] = event.severity

        # The manual says to restore electrical power first, because the fuel pump depends on it.
        # So the voltage sensor is always handled first and the rest are handled in the order they appeared.
        sensor_names = list(severity_by_sensor.keys())
        if "bus_voltage_v" in sensor_names:
            sensor_names.remove("bus_voltage_v")
            sensor_names.insert(0, "bus_voltage_v")

        lines = []
        sources = []
        for number, sensor_name in enumerate(sensor_names, start=1):
            reading = self.get_latest_reading(device.id, sensor_name)
            passage = self.search_manual(sensor_name)

            line = str(number) + ". " + sensor_name + " is " + severity_by_sensor[sensor_name]
            if reading is not None:
                line += " (latest value " + str(reading.value) + ")"
            if passage is not None:
                line += ". The manual says: " + passage["text"] + " [Page " + str(passage["page"]) + "]"
                source = "Page " + str(passage["page"]) + ": " + passage["title"]
                if source not in sources:
                    sources.append(source)
            lines.append(line)

        # The work order is critical if any of its sensors is critical.
        severity = "warning"
        if "critical" in severity_by_sensor.values():
            severity = "critical"

        title = "Check " + ", ".join(sensor_names) + " on " + device.name
        work_order = models.WorkOrder(
            device_id=device.id,
            title=title[:200],
            description="\n".join(lines),
            severity=severity,
            status="draft",
            sources=json.dumps(sources),
            trace=json.dumps(self.trace),
        )
        self.db.add(work_order)
        self.db.commit()
        self.db.refresh(work_order)
        return work_order
