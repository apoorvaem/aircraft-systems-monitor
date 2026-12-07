# Imports the models, the manual search, the sensor search words from the agent and the risk score.
from . import models
from .agent import SENSOR_SEARCH_WORDS
from .assistant import manual_search
from .risk_score import calculate_risk
from .simulator import SENSORS

# Shows which sensor depends on another sensor.
# The fuel pump runs on electrical power, so a fuel pressure problem can be caused by a voltage problem.
DEPENDS_ON = {"fuel_pressure_psi": "bus_voltage_v"}

# A short description of the problem for each sensor, used as the probable cause when that sensor is the root.
CAUSE_TEXT = {
    "bus_voltage_v": "Electrical power failure or low bus voltage",
    "fuel_pressure_psi": "Fuel pressure loss while the electrical system is normal, so the pump or fuel lines may be at fault",
    "engine_temp_c": "Engine overheating",
    "engine_rpm": "Engine running at too high a speed",
    "fuel_level_pct": "Low fuel level",
}


# Finds the sensors that are the likely root of the problem.
# A sensor is a root if the sensor it depends on does not have an event too, because then nothing upstream explains it.
def find_root_sensors(sensors_with_events):
    roots = []
    for sensor_name in sensors_with_events:
        upstream = DEPENDS_ON.get(sensor_name)
        if upstream is None or upstream not in sensors_with_events:
            roots.append(sensor_name)
    return roots


# Builds a root cause report for a device from its open events.
# Returns None if the device has no open events.
def build_report(db, device):
    events = (
        db.query(models.Event)
        .filter(models.Event.device_id == device.id, models.Event.resolved == False)
        .order_by(models.Event.id)
        .all()
    )
    if len(events) == 0:
        return None

    # Groups the events by sensor and keeps the worst severity and the first event of each sensor.
    first_event = {}
    worst_severity = {}
    event_count = {}
    for event in events:
        if event.sensor not in first_event:
            first_event[event.sensor] = event
            worst_severity[event.sensor] = event.severity
        if event.severity == "critical":
            worst_severity[event.sensor] = "critical"
        event_count[event.sensor] = event_count.get(event.sensor, 0) + 1

    sensors_with_events = list(first_event.keys())
    roots = find_root_sensors(sensors_with_events)

    # If more than one sensor could be the root, the critical one that has the highest weight in the risk score comes first.
    risk_weights = {
        "bus_voltage_v": 30,
        "fuel_pressure_psi": 25,
        "engine_temp_c": 25,
        "fuel_level_pct": 15,
        "engine_rpm": 5,
    }
    roots.sort(key=lambda name: (worst_severity[name] == "critical", risk_weights[name]), reverse=True)
    main_root = roots[0]

    # The sensors that were probably affected because they depend on the root.
    affected = [name for name in sensors_with_events if DEPENDS_ON.get(name) == main_root]

    # Looks up the latest value of each sensor with an event, as evidence.
    evidence = []
    for sensor_name in sensors_with_events:
        latest = (
            db.query(models.Reading)
            .filter(models.Reading.device_id == device.id, models.Reading.sensor == sensor_name)
            .order_by(models.Reading.id.desc())
            .first()
        )
        evidence.append(
            {
                "sensor": sensor_name,
                "severity": worst_severity[sensor_name],
                "events": event_count[sensor_name],
                "first_value": first_event[sensor_name].value,
                "latest_value": latest.value if latest is not None else None,
            }
        )

    # Finds the recommended action in the manual, using the root sensor.
    passages = manual_search.search(SENSOR_SEARCH_WORDS.get(main_root, main_root.replace("_", " ")), top_count=1)
    action = "No matching page was found in the manual."
    source = None
    if len(passages) > 0:
        action = passages[0]["text"]
        source = "Page " + str(passages[0]["page"]) + ": " + passages[0]["title"]

    # Uses the newest valid reading of each sensor to calculate the risk score.
    values = {}
    for sensor_name in SENSORS:
        reading = (
            db.query(models.Reading)
            .filter(
                models.Reading.device_id == device.id,
                models.Reading.sensor == sensor_name,
                models.Reading.valid == True,
            )
            .order_by(models.Reading.id.desc())
            .first()
        )
        if reading is not None:
            values[sensor_name] = reading.value
    risk = calculate_risk(values)

    timeline = []
    for event in events:
        timeline.append(
            {"time": str(event.time), "sensor": event.sensor, "severity": event.severity, "value": event.value}
        )

    report = {
        "device": device.name,
        "probable_cause": {"sensor": main_root, "description": CAUSE_TEXT[main_root], "affected_sensors": affected},
        "other_possible_roots": roots[1:],
        "timeline": timeline,
        "evidence": evidence,
        "recommended_action": action,
        "source": source,
        "risk": {"score": risk["score"], "level": risk["level"]},
    }
    report["markdown"] = write_markdown(report)
    return report


# Writes the report as text in markdown, so it can be read or saved as a file.
def write_markdown(report):
    lines = [
        "# Root cause report: " + report["device"],
        "",
        "All data is simulated. Risk score: " + str(report["risk"]["score"]) + " (" + report["risk"]["level"] + ").",
        "",
        "## Probable cause",
        "",
        report["probable_cause"]["description"] + ".",
    ]
    if len(report["probable_cause"]["affected_sensors"]) > 0:
        lines.append(
            "It probably also caused problems with: " + ", ".join(report["probable_cause"]["affected_sensors"]) + "."
        )
    if len(report["other_possible_roots"]) > 0:
        lines.append(
            "Other sensors with problems that this does not explain: " + ", ".join(report["other_possible_roots"]) + "."
        )

    lines += ["", "## Timeline", ""]
    for step in report["timeline"]:
        lines.append(
            "- " + step["time"] + ": " + step["sensor"] + " " + step["severity"] + " (" + str(step["value"]) + ")"
        )

    lines += [
        "",
        "## Evidence",
        "",
        "| Sensor | Severity | Events | First value | Latest value |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in report["evidence"]:
        lines.append(
            "| "
            + item["sensor"]
            + " | "
            + item["severity"]
            + " | "
            + str(item["events"])
            + " | "
            + str(item["first_value"])
            + " | "
            + str(item["latest_value"])
            + " |"
        )

    lines += ["", "## Recommended action", "", report["recommended_action"]]
    if report["source"] is not None:
        lines.append("")
        lines.append("Source: " + report["source"])
    return "\n".join(lines) + "\n"
