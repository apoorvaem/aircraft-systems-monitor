# Imports the database models and the list of sensors with their possible ranges.
from . import models
from .simulator import SENSORS


# Looks through the saved data for things that do not add up and returns them as a list of short sentences.
# An empty list means that nothing looks wrong.
def find_problems(db):
    problems = []
    names = {device.id: device.name for device in db.query(models.Device).all()}

    # Finds which sensors every aircraft has reported at least once.
    reported = {}
    for device_id, sensor in db.query(models.Reading.device_id, models.Reading.sensor).distinct().all():
        reported.setdefault(device_id, set()).add(sensor)

    # An aircraft with no readings, or missing a sensor, cannot be monitored properly.
    for device_id, name in names.items():
        if device_id not in reported:
            problems.append(name + " has no readings at all.")
            continue
        for sensor in SENSORS:
            if sensor not in reported[device_id]:
                problems.append(name + " has never reported " + sensor + ".")

    # Readings marked as invalid are counted for each aircraft and sensor.
    invalid_counts = {}
    for reading in db.query(models.Reading).filter(models.Reading.valid == False).all():
        key = (names.get(reading.device_id, "unknown aircraft"), reading.sensor)
        invalid_counts[key] = invalid_counts.get(key, 0) + 1
    for (name, sensor), count in sorted(invalid_counts.items()):
        problems.append(name + " has " + str(count) + " invalid " + sensor + " reading(s). The sensor may be faulty.")

    # A reading that is marked as valid but is outside of the sensor's range means the data was saved wrongly.
    for reading in db.query(models.Reading).filter(models.Reading.valid == True).all():
        sensor = SENSORS.get(reading.sensor)
        if sensor is not None and not (sensor.min_value <= reading.value <= sensor.max_value):
            problems.append(
                "Reading "
                + str(reading.id)
                + " is marked valid but "
                + str(reading.value)
                + " is outside the range of "
                + reading.sensor
                + "."
            )

    # An event should come from a real reading. If the aircraft never sent that sensor, the event is suspicious.
    for event in db.query(models.Event).all():
        if event.sensor not in reported.get(event.device_id, set()):
            problems.append(
                "Event "
                + str(event.id)
                + " is about "
                + event.sensor
                + ", but "
                + names.get(event.device_id, "an unknown aircraft")
                + " has no readings for it."
            )

    return problems


# Writes the problems as a short text report.
def write_problem_report(problems):
    if len(problems) == 0:
        return "Data check: nothing looks wrong.\n"
    lines = ["Data check: " + str(len(problems)) + " thing(s) to look at.", ""]
    for problem in problems:
        lines.append("- " + problem)
    return "\n".join(lines) + "\n"
