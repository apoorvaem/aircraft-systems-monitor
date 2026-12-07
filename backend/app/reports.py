# Imports csv and io to write a CSV file in memory, and the database models used to count the data.
import csv
import io
from datetime import datetime, timedelta, timezone

from sqlalchemy import func

from . import models


# Counts what happened in the last number of days and returns it as a dictionary.
# This is used for the weekly report.
def get_summary(db, days=7):
    since = datetime.now(timezone.utc) - timedelta(days=days)

    total_readings = db.query(func.count(models.Reading.id)).filter(models.Reading.time >= since).scalar()
    invalid_readings = (
        db.query(func.count(models.Reading.id))
        .filter(models.Reading.time >= since, models.Reading.valid == False)
        .scalar()
    )

    # Counts the events of each severity.
    events_by_severity = {"critical": 0, "warning": 0}
    severity_rows = (
        db.query(models.Event.severity, func.count(models.Event.id))
        .filter(models.Event.time >= since)
        .group_by(models.Event.severity)
        .all()
    )
    for severity, count in severity_rows:
        events_by_severity[severity] = count

    # Counts the events of each sensor, to show which sensor has the most problems.
    events_by_sensor = {}
    sensor_rows = (
        db.query(models.Event.sensor, func.count(models.Event.id))
        .filter(models.Event.time >= since)
        .group_by(models.Event.sensor)
        .all()
    )
    for sensor, count in sensor_rows:
        events_by_sensor[sensor] = count

    open_events = db.query(func.count(models.Event.id)).filter(models.Event.resolved == False).scalar()
    draft_work_orders = db.query(func.count(models.WorkOrder.id)).filter(models.WorkOrder.status == "draft").scalar()

    invalid_percent = 0
    if total_readings > 0:
        invalid_percent = round(invalid_readings / total_readings * 100, 1)

    return {
        "days": days,
        "devices": db.query(func.count(models.Device.id)).scalar(),
        "readings": total_readings,
        "invalid_readings": invalid_readings,
        "invalid_percent": invalid_percent,
        "events_by_severity": events_by_severity,
        "events_by_sensor": events_by_sensor,
        "open_events": open_events,
        "draft_work_orders": draft_work_orders,
    }


# Writes the summary as a short text report in markdown.
def write_report(summary):
    lines = [
        "# Weekly report",
        "",
        "Covers the last " + str(summary["days"]) + " days. All data is simulated.",
        "",
        "- Devices: " + str(summary["devices"]),
        "- Readings: "
        + str(summary["readings"])
        + " ("
        + str(summary["invalid_readings"])
        + " invalid, "
        + str(summary["invalid_percent"])
        + "%)",
        "- Critical events: " + str(summary["events_by_severity"]["critical"]),
        "- Warning events: " + str(summary["events_by_severity"]["warning"]),
        "- Events still open: " + str(summary["open_events"]),
        "- Work orders waiting for approval: " + str(summary["draft_work_orders"]),
        "",
        "## Events by sensor",
        "",
    ]
    if len(summary["events_by_sensor"]) == 0:
        lines.append("No events.")
    for sensor, count in sorted(summary["events_by_sensor"].items(), key=lambda item: item[1], reverse=True):
        lines.append("- " + sensor + ": " + str(count))
    return "\n".join(lines) + "\n"


# Writes every event as a CSV file, as text, so it can be opened in Excel.
def write_events_csv(db):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "device_id", "sensor", "severity", "value", "message", "time", "resolved"])

    for event in db.query(models.Event).order_by(models.Event.id).all():
        writer.writerow(
            [
                event.id,
                event.device_id,
                event.sensor,
                event.severity,
                event.value,
                event.message,
                event.time,
                event.resolved,
            ]
        )
    return output.getvalue()
