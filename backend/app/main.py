# Imports the tools used to build the API and talk to the database.
import json
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from . import models, schemas
from .agent import Agent
from .aircraft_model import SCENARIOS, TRIGGERS, AircraftModel
from .alerts import check_reading
from .assistant import answer_question
from .config import API_KEYS
from .risk_score import calculate_risk
from .root_cause import build_report
from .reports import get_summary, write_events_csv, write_report
from .db import Base, SessionLocal, engine, get_db
from .simulator import DEFAULT_THRESHOLDS, SENSORS, Simulator, is_valid

# Creates the API. All of the data is simulated.
app = FastAPI(title="Flight Systems Monitor", description="Simulated aircraft telemetry. All data is simulated.")


# Creates the database tables and adds the default thresholds if they are not there yet.
def setup_database():
    Base.metadata.create_all(engine)

    db = SessionLocal()
    for sensor_name, limits in DEFAULT_THRESHOLDS.items():
        existing = db.query(models.Threshold).filter(models.Threshold.sensor == sensor_name).first()
        if existing is None:
            db.add(models.Threshold(sensor=sensor_name, **limits))
    db.commit()
    db.close()


# Runs once when the application starts.
setup_database()


# Finds the role that belongs to the API key sent in the X-API-Key header.
# Stops the request with a 401 error if the key is missing or wrong.
def get_role(x_api_key: str | None = Header(default=None)):
    role = API_KEYS.get(x_api_key or "")
    if role is None:
        raise HTTPException(401, "missing or invalid X-API-Key")
    return role


# Only lets the request through if the key belongs to an admin.
def require_admin(role: str = Depends(get_role)):
    if role != "admin":
        raise HTTPException(403, "admin role required")
    return role


# Finds a device by its id. Stops the request with a 404 error if it does not exist.
def get_device_or_404(db, device_id):
    device = db.get(models.Device, device_id)
    if device is None:
        raise HTTPException(404, "device not found")
    return device


# Saves one reading. If the reading is valid and past a threshold, an event is created as well.
# Invalid readings are saved, but they do not create events because the sensor is probably faulty.
def save_reading(db, device, sensor_name, value):
    valid = is_valid(SENSORS[sensor_name], value)
    reading = models.Reading(device_id=device.id, sensor=sensor_name, value=value, valid=valid)
    db.add(reading)

    if valid:
        threshold = db.query(models.Threshold).filter(models.Threshold.sensor == sensor_name).first()
        severity = None
        if threshold is not None:
            severity = check_reading(threshold, value)

        if severity is not None:
            message = sensor_name + " = " + str(value) + " (" + severity + ")"
            db.add(models.Event(device_id=device.id, sensor=sensor_name, severity=severity,
                                value=value, message=message))

    db.commit()
    db.refresh(reading)
    return reading


# Checks that the server is running. This does not need an API key.
@app.get("/health")
def health():
    return {"status": "ok"}


# Creates a new device. Only an admin can do this.
@app.post("/devices", response_model=schemas.DeviceOut, status_code=201)
def create_device(body: schemas.DeviceIn, db: Session = Depends(get_db), role: str = Depends(require_admin)):
    existing = db.query(models.Device).filter(models.Device.name == body.name).first()
    if existing is not None:
        raise HTTPException(409, "device name already exists")

    device = models.Device(name=body.name, kind=body.kind)
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


# Lists every device.
@app.get("/devices", response_model=list[schemas.DeviceOut])
def list_devices(db: Session = Depends(get_db), role: str = Depends(get_role)):
    return db.query(models.Device).order_by(models.Device.id).all()


# Adds one reading to a device. Only an admin can do this.
@app.post("/devices/{device_id}/readings", response_model=schemas.ReadingOut, status_code=201)
def add_reading(device_id: int, body: schemas.ReadingIn, db: Session = Depends(get_db),
                role: str = Depends(require_admin)):
    device = get_device_or_404(db, device_id)
    if body.sensor not in SENSORS:
        raise HTTPException(422, "unknown sensor, choose from " + str(sorted(SENSORS)))
    return save_reading(db, device, body.sensor, body.value)


# Lists the newest readings of a device. They can be filtered by sensor.
@app.get("/devices/{device_id}/readings", response_model=list[schemas.ReadingOut])
def list_readings(device_id: int, sensor: str | None = None, limit: int = Query(100, ge=1, le=1000),
                  db: Session = Depends(get_db), role: str = Depends(get_role)):
    get_device_or_404(db, device_id)

    query = db.query(models.Reading).filter(models.Reading.device_id == device_id)
    if sensor is not None:
        query = query.filter(models.Reading.sensor == sensor)
    return query.order_by(models.Reading.id.desc()).limit(limit).all()


# Shows the overall state of a device and the latest value of each sensor.
# The state is "critical" if any critical event is open, "warning" if only warnings are open and "ok" otherwise.
@app.get("/devices/{device_id}/status")
def device_status(device_id: int, db: Session = Depends(get_db), role: str = Depends(get_role)):
    get_device_or_404(db, device_id)

    # Finds the newest reading of each sensor.
    latest = {}
    for sensor_name in SENSORS:
        reading = (db.query(models.Reading)
                   .filter(models.Reading.device_id == device_id, models.Reading.sensor == sensor_name)
                   .order_by(models.Reading.id.desc()).first())
        if reading is not None:
            latest[sensor_name] = {"value": reading.value, "valid": reading.valid, "time": reading.time}

    # Counts the events that are still open.
    open_events = (db.query(func.count(models.Event.id))
                   .filter(models.Event.device_id == device_id, models.Event.resolved == False).scalar())
    critical_events = (db.query(func.count(models.Event.id))
                       .filter(models.Event.device_id == device_id, models.Event.resolved == False,
                               models.Event.severity == "critical").scalar())

    if critical_events > 0:
        state = "critical"
    elif open_events > 0:
        state = "warning"
    else:
        state = "ok"

    return {"device_id": device_id, "state": state, "open_events": open_events, "latest": latest}


# Lists the newest events. They can be filtered by severity and by whether they are resolved.
@app.get("/events", response_model=list[schemas.EventOut])
def list_events(severity: str | None = None, resolved: bool | None = None,
                limit: int = Query(100, ge=1, le=1000),
                db: Session = Depends(get_db), role: str = Depends(get_role)):
    query = db.query(models.Event)
    if severity is not None:
        query = query.filter(models.Event.severity == severity)
    if resolved is not None:
        query = query.filter(models.Event.resolved == resolved)
    return query.order_by(models.Event.id.desc()).limit(limit).all()


# Marks an event as resolved. Only an admin can do this.
@app.post("/events/{event_id}/resolve", response_model=schemas.EventOut)
def resolve_event(event_id: int, db: Session = Depends(get_db), role: str = Depends(require_admin)):
    event = db.get(models.Event, event_id)
    if event is None:
        raise HTTPException(404, "event not found")

    event.resolved = True
    db.commit()
    db.refresh(event)
    return event


# Lists the thresholds of every sensor.
@app.get("/thresholds", response_model=list[schemas.ThresholdOut])
def list_thresholds(db: Session = Depends(get_db), role: str = Depends(get_role)):
    return db.query(models.Threshold).all()


# Changes the thresholds of one sensor. Only an admin can do this.
@app.put("/thresholds/{sensor}", response_model=schemas.ThresholdOut)
def set_threshold(sensor: str, body: schemas.ThresholdIn, db: Session = Depends(get_db),
                  role: str = Depends(require_admin)):
    threshold = db.query(models.Threshold).filter(models.Threshold.sensor == sensor).first()
    if threshold is None:
        raise HTTPException(404, "unknown sensor")

    threshold.warn_high = body.warn_high
    threshold.crit_high = body.crit_high
    threshold.warn_low = body.warn_low
    threshold.crit_low = body.crit_low
    db.commit()
    db.refresh(threshold)
    return threshold


# Creates simulated readings with some noise for every sensor.
# A fault can be added to one sensor to show how an alert is created. Only an admin can do this.
@app.post("/devices/{device_id}/simulate", response_model=list[schemas.ReadingOut], status_code=201)
def simulate(device_id: int, ticks: int = Query(1, ge=1, le=500), seed: int | None = None,
             fault_sensor: str | None = None, fault_drift: float = 0.0,
             db: Session = Depends(get_db), role: str = Depends(require_admin)):
    device = get_device_or_404(db, device_id)

    simulator = Simulator(seed)
    if fault_sensor is not None:
        if fault_sensor not in SENSORS:
            raise HTTPException(422, "unknown fault_sensor")
        simulator.inject_fault(fault_sensor, fault_drift)

    saved = []
    for tick in range(ticks):
        readings = simulator.step()
        for sensor_name, result in readings.items():
            value = result[0]
            saved.append(save_reading(db, device, sensor_name, value))
    return saved


# Runs the original aircraft model through a scenario and saves every step as readings.
# name is one of normal, high_altitude, engine_stress or electrical_fault.
# trigger can start a failure before the first step: engine_overheat, low_fuel, power_failure or reset_all.
# A power failure cuts the fuel pressure and puts the engine in a warning state, like in the original project.
@app.post("/devices/{device_id}/scenario", response_model=list[schemas.ReadingOut], status_code=201)
def run_scenario(device_id: int, name: str = "normal", steps: int = Query(1, ge=1, le=100),
                 trigger: str | None = None, db: Session = Depends(get_db),
                 role: str = Depends(require_admin)):
    device = get_device_or_404(db, device_id)

    if name not in SCENARIOS:
        raise HTTPException(422, "unknown scenario, choose from " + str(sorted(SCENARIOS)))
    if trigger is not None and trigger not in TRIGGERS:
        raise HTTPException(422, "unknown trigger, choose from " + str(TRIGGERS))

    model = AircraftModel()
    if trigger is not None:
        model.trigger(trigger)

    saved = []
    for step in range(steps):
        model.step(name)
        for sensor_name, value in model.readings().items():
            saved.append(save_reading(db, device, sensor_name, value))
    return saved


# Answers a question about the aircraft systems by using the maintenance manual.
# If a device id is given, the sensors that have open events on that device are added to the search.
# The answer always lists the manual pages that it used. Any API key can ask a question.
@app.post("/assistant/ask", response_model=schemas.AskOut)
def ask_assistant(body: schemas.AskIn, db: Session = Depends(get_db), role: str = Depends(get_role)):
    extra_words = ""

    if body.device_id is not None:
        get_device_or_404(db, body.device_id)
        open_events = (db.query(models.Event)
                       .filter(models.Event.device_id == body.device_id, models.Event.resolved == False).all())
        for event in open_events:
            extra_words += " " + event.sensor.replace("_", " ")

    return answer_question(body.question, extra_words)


# Turns a work order from the database into the format that is sent back, where the sources and the trace are lists.
def work_order_to_output(work_order):
    return schemas.WorkOrderOut(
        id=work_order.id,
        device_id=work_order.device_id,
        title=work_order.title,
        description=work_order.description,
        severity=work_order.severity,
        status=work_order.status,
        sources=json.loads(work_order.sources),
        trace=json.loads(work_order.trace),
        created_time=work_order.created_time,
        decided_time=work_order.decided_time,
    )


# Finds a work order by its id. Stops the request with a 404 error if it does not exist.
def get_work_order_or_404(db, work_order_id):
    work_order = db.get(models.WorkOrder, work_order_id)
    if work_order is None:
        raise HTTPException(404, "work order not found")
    return work_order


# Runs the agent on a device. The agent looks at the open events and the manual and saves a draft work order.
# The draft does nothing until an admin approves it. Only one draft can wait for approval on a device at a time.
@app.post("/devices/{device_id}/agent/run", response_model=None, status_code=201)
def run_agent(device_id: int, db: Session = Depends(get_db), role: str = Depends(require_admin)):
    device = get_device_or_404(db, device_id)

    waiting = (db.query(models.WorkOrder)
               .filter(models.WorkOrder.device_id == device_id, models.WorkOrder.status == "draft").first())
    if waiting is not None:
        raise HTTPException(409, "a draft work order is already waiting for approval")

    work_order = Agent(db).run(device)
    if work_order is None:
        return JSONResponse({"message": "no open events, so there is nothing to do"}, status_code=200)
    return work_order_to_output(work_order)


# Lists the work orders, newest first. They can be filtered by status.
@app.get("/work-orders", response_model=list[schemas.WorkOrderOut])
def list_work_orders(status: str | None = None, db: Session = Depends(get_db), role: str = Depends(get_role)):
    query = db.query(models.WorkOrder)
    if status is not None:
        query = query.filter(models.WorkOrder.status == status)
    work_orders = query.order_by(models.WorkOrder.id.desc()).all()
    return [work_order_to_output(work_order) for work_order in work_orders]


# Changes a draft work order to approved or rejected. Only drafts can be decided and only an admin can do it.
def decide_work_order(db, work_order_id, new_status):
    work_order = get_work_order_or_404(db, work_order_id)
    if work_order.status != "draft":
        raise HTTPException(409, "this work order was already " + work_order.status)

    work_order.status = new_status
    work_order.decided_time = datetime.now(timezone.utc)
    db.commit()
    db.refresh(work_order)
    return work_order_to_output(work_order)


# Approves a draft work order.
@app.post("/work-orders/{work_order_id}/approve", response_model=schemas.WorkOrderOut)
def approve_work_order(work_order_id: int, db: Session = Depends(get_db), role: str = Depends(require_admin)):
    return decide_work_order(db, work_order_id, "approved")


# Rejects a draft work order.
@app.post("/work-orders/{work_order_id}/reject", response_model=schemas.WorkOrderOut)
def reject_work_order(work_order_id: int, db: Session = Depends(get_db), role: str = Depends(require_admin)):
    return decide_work_order(db, work_order_id, "rejected")


# Shows the summary of the last few days as data, for example for a dashboard.
@app.get("/reports/summary")
def report_summary(days: int = Query(7, ge=1, le=365), db: Session = Depends(get_db), role: str = Depends(get_role)):
    return get_summary(db, days)


# Shows the same summary as a short written report in markdown.
@app.get("/reports/weekly", response_class=PlainTextResponse)
def report_weekly(days: int = Query(7, ge=1, le=365), db: Session = Depends(get_db), role: str = Depends(get_role)):
    return write_report(get_summary(db, days))


# Downloads every event as a CSV file that can be opened in Excel.
@app.get("/reports/events.csv", response_class=PlainTextResponse)
def report_events_csv(db: Session = Depends(get_db), role: str = Depends(get_role)):
    return PlainTextResponse(write_events_csv(db), media_type="text/csv")


# Calculates the failure risk score of a device from its newest valid reading of each sensor.
# How the score is worked out is written in docs/risk_score_spec.md.
@app.get("/devices/{device_id}/risk")
def device_risk(device_id: int, db: Session = Depends(get_db), role: str = Depends(get_role)):
    get_device_or_404(db, device_id)

    values = {}
    for sensor_name in SENSORS:
        reading = (db.query(models.Reading)
                   .filter(models.Reading.device_id == device_id, models.Reading.sensor == sensor_name,
                           models.Reading.valid == True)
                   .order_by(models.Reading.id.desc()).first())
        if reading is not None:
            values[sensor_name] = reading.value

    return calculate_risk(values)


# Builds a root cause report for a device: the probable cause, a timeline, the evidence and the action from the manual.
# A device with no open events has nothing to report, so this gives a 404.
@app.get("/devices/{device_id}/root-cause-report")
def root_cause_report(device_id: int, db: Session = Depends(get_db), role: str = Depends(get_role)):
    device = get_device_or_404(db, device_id)
    report = build_report(db, device)
    if report is None:
        raise HTTPException(404, "no open events on this device")
    return report
