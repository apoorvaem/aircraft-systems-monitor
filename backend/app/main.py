# Imports the tools used to build the API and talk to the database.
import asyncio
import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from . import models, schemas
from .agent import Agent
from .aircraft_model import DESCRIPTIONS, SCENARIOS, TRIGGERS, AircraftModel
from .alerts import check_reading
from .assistant import answer_question
from .config import API_KEYS, CORS_ORIGINS, LIVE_SECONDS, LIVE_SIMULATION, SEED_DEMO_FLEET
from .live import LiveSimulation
from .risk_score import calculate_risk
from .root_cause import build_report
from .game import CAUSES, SHIFTS, manual_pages, start_shift
from .data_check import find_problems, write_problem_report
from .excel_report import build_workbook
from .reports import get_summary, write_events_csv, write_report
from .db import Base, SessionLocal, engine, get_db
from .simulator import DEFAULT_THRESHOLDS, SENSORS, Simulator, is_valid

# Creates the API. All of the data is simulated.
live = LiveSimulation()


# Starts the live simulation when the application starts and stops it when the application stops.
# Every few seconds it gives every aircraft new readings. The work runs in another thread so the API stays fast.
@asynccontextmanager
async def lifespan(app):
    task = None
    if LIVE_SIMULATION:
        task = asyncio.create_task(run_live_simulation())
    yield
    if task is not None:
        task.cancel()


async def run_live_simulation():
    while True:
        await asyncio.sleep(LIVE_SECONDS)
        await asyncio.to_thread(live_tick)


# Gives every aircraft one new set of readings. It uses its own database session because it runs outside of a request.
def live_tick():
    db = SessionLocal()
    try:
        live.tick(db, save_reading)
    except Exception as problem:
        # One failed step should never stop the simulation.
        print("live simulation step failed:", problem)
        db.rollback()
    finally:
        db.close()


app = FastAPI(
    title="Flight Systems Monitor",
    description="Simulated aircraft telemetry. All data is simulated.",
    lifespan=lifespan,
)


# Lets the React app, which runs on a different address, send requests to the API from the browser.
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


# The demo aircraft that are added the first time the application starts. They only have numbered names, so they are not mistaken for real aircraft.
DEMO_FLEET = ["Aircraft 1", "Aircraft 2", "Aircraft 3", "Aircraft 4"]


# Adds the demo aircraft with some earlier readings, so the charts are not empty the first time the page is opened.
def add_demo_fleet(db):
    for name in DEMO_FLEET:
        device = models.Device(name=name)
        db.add(device)
        db.commit()
        simulator = Simulator(device.id)
        for step in range(40):
            for sensor_name, result in simulator.step().items():
                save_reading(db, device, sensor_name, result[0], commit=False)
        db.commit()


# Creates the database tables and adds the default thresholds if they are not there yet.
def setup_database():
    Base.metadata.create_all(engine)

    db = SessionLocal()
    for sensor_name, limits in DEFAULT_THRESHOLDS.items():
        existing = db.query(models.Threshold).filter(models.Threshold.sensor == sensor_name).first()
        if existing is None:
            db.add(models.Threshold(sensor=sensor_name, **limits))
    db.commit()

    if SEED_DEMO_FLEET and db.query(models.Device).count() == 0:
        add_demo_fleet(db)
    db.close()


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
def save_reading(db, device, sensor_name, value, commit=True):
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
            db.add(
                models.Event(device_id=device.id, sensor=sensor_name, severity=severity, value=value, message=message)
            )

    # A caller that saves many readings can leave the commit until the end, which is much faster.
    if commit:
        db.commit()
        db.refresh(reading)
    else:
        db.flush()
    return reading


# Runs once when the application starts. It has to come after save_reading, because the demo fleet uses it.
setup_database()


# Checks that the server is running. This does not need an API key.
@app.get("/health")
def health():
    return {"status": "ok"}


# Tells the front end whether new readings are being created by themselves, and how often.
@app.get("/live")
def live_status(role: str = Depends(get_role)):
    return {"enabled": LIVE_SIMULATION, "seconds": LIVE_SECONDS}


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
def add_reading(
    device_id: int, body: schemas.ReadingIn, db: Session = Depends(get_db), role: str = Depends(require_admin)
):
    device = get_device_or_404(db, device_id)
    if body.sensor not in SENSORS:
        raise HTTPException(422, "unknown sensor, choose from " + str(sorted(SENSORS)))
    live.hold(device.id)
    return save_reading(db, device, body.sensor, body.value)


# Lists the newest readings of a device. They can be filtered by sensor.
@app.get("/devices/{device_id}/readings", response_model=list[schemas.ReadingOut])
def list_readings(
    device_id: int,
    sensor: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    role: str = Depends(get_role),
):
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
        reading = (
            db.query(models.Reading)
            .filter(models.Reading.device_id == device_id, models.Reading.sensor == sensor_name)
            .order_by(models.Reading.id.desc())
            .first()
        )
        if reading is not None:
            latest[sensor_name] = {"value": reading.value, "valid": reading.valid, "time": reading.time}

    # Counts the events that are still open.
    open_events = (
        db.query(func.count(models.Event.id))
        .filter(models.Event.device_id == device_id, models.Event.resolved == False)
        .scalar()
    )
    critical_events = (
        db.query(func.count(models.Event.id))
        .filter(
            models.Event.device_id == device_id, models.Event.resolved == False, models.Event.severity == "critical"
        )
        .scalar()
    )

    if critical_events > 0:
        state = "critical"
    elif open_events > 0:
        state = "warning"
    else:
        state = "ok"

    return {"device_id": device_id, "state": state, "open_events": open_events, "latest": latest}


# Lists the newest events. They can be filtered by severity and by whether they are resolved.
@app.get("/events", response_model=list[schemas.EventOut])
def list_events(
    severity: str | None = None,
    resolved: bool | None = None,
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    role: str = Depends(get_role),
):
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
def set_threshold(
    sensor: str, body: schemas.ThresholdIn, db: Session = Depends(get_db), role: str = Depends(require_admin)
):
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
def simulate(
    device_id: int,
    ticks: int = Query(1, ge=1, le=500),
    seed: int | None = None,
    fault_sensor: str | None = None,
    fault_drift: float = 0.0,
    db: Session = Depends(get_db),
    role: str = Depends(require_admin),
):
    device = get_device_or_404(db, device_id)
    live.hold(device.id)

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


# Lists every scenario that can be run. The four that come with the project are first, then the ones people made.
@app.get("/scenarios", response_model=list[schemas.ScenarioOut])
def list_scenarios(db: Session = Depends(get_db), role: str = Depends(get_role)):
    result = [schemas.ScenarioOut(name=name, description=DESCRIPTIONS[name], built_in=True) for name in SCENARIOS]
    for custom in db.query(models.CustomScenario).order_by(models.CustomScenario.id).all():
        result.append(schemas.ScenarioOut.model_validate(custom, from_attributes=True))
    return result


# Saves a new scenario. Only an admin can do this. The name has to be different from every other scenario.
@app.post("/scenarios", response_model=schemas.ScenarioOut, status_code=201)
def create_scenario(body: schemas.ScenarioIn, db: Session = Depends(get_db), role: str = Depends(require_admin)):
    name = body.name.strip()
    taken = name in SCENARIOS or db.query(models.CustomScenario).filter(models.CustomScenario.name == name).first()
    if taken:
        raise HTTPException(409, "a scenario with this name already exists")

    values = body.model_dump()
    values["name"] = name
    scenario = models.CustomScenario(**values)
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return schemas.ScenarioOut.model_validate(scenario, from_attributes=True)


# Deletes a scenario that a person made. The four scenarios that come with the project cannot be deleted.
@app.delete("/scenarios/{scenario_id}", status_code=204)
def delete_scenario(scenario_id: int, db: Session = Depends(get_db), role: str = Depends(require_admin)):
    scenario = db.get(models.CustomScenario, scenario_id)
    if scenario is None:
        raise HTTPException(404, "scenario not found")
    db.delete(scenario)
    db.commit()


# Runs a scenario that a person made. It starts from the latest value of each sensor, so running it again carries on from where the aircraft is now.
# A value is kept inside the range the sensor can measure.
def run_custom_scenario(db, device, scenario, steps):
    current = {}
    for sensor_name, sensor in SENSORS.items():
        latest = (
            db.query(models.Reading)
            .filter(
                models.Reading.device_id == device.id,
                models.Reading.sensor == sensor_name,
                models.Reading.valid == True,
            )
            .order_by(models.Reading.id.desc())
            .first()
        )
        current[sensor_name] = latest.value if latest is not None else sensor.normal_value

    saved = []
    for step in range(steps):
        for sensor_name, sensor in SENSORS.items():
            change = getattr(scenario, sensor_name)
            current[sensor_name] = min(sensor.max_value, max(sensor.min_value, current[sensor_name] + change))
            saved.append(save_reading(db, device, sensor_name, current[sensor_name]))
    return saved


# Runs a scenario on a device and saves every step as readings.
# name is one of the four built-in scenarios (normal, high_altitude, engine_stress, electrical_fault) or the name of a scenario that was saved.
# trigger can start a failure before the first step: engine_overheat, low_fuel, power_failure or reset_all. It only works with the built-in scenarios.
# A power failure cuts the fuel pressure and puts the engine in a warning state, like in the original project.
@app.post("/devices/{device_id}/scenario", response_model=list[schemas.ReadingOut], status_code=201)
def run_scenario(
    device_id: int,
    name: str = "normal",
    steps: int = Query(1, ge=1, le=100),
    trigger: str | None = None,
    db: Session = Depends(get_db),
    role: str = Depends(require_admin),
):
    device = get_device_or_404(db, device_id)
    live.hold(device.id)

    if trigger is not None and trigger not in TRIGGERS:
        raise HTTPException(422, "unknown trigger, choose from " + str(TRIGGERS))

    if name not in SCENARIOS:
        custom = db.query(models.CustomScenario).filter(models.CustomScenario.name == name).first()
        if custom is None:
            raise HTTPException(422, "unknown scenario, choose from " + str(sorted(SCENARIOS)) + " or a saved scenario")
        if trigger is not None:
            raise HTTPException(422, "a failure can only be started with a built-in scenario")
        return run_custom_scenario(db, device, custom, steps)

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
        open_events = (
            db.query(models.Event)
            .filter(models.Event.device_id == body.device_id, models.Event.resolved == False)
            .all()
        )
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

    waiting = (
        db.query(models.WorkOrder)
        .filter(models.WorkOrder.device_id == device_id, models.WorkOrder.status == "draft")
        .first()
    )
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


# Downloads an Excel workbook with a summary, every event and the data check.
@app.get("/reports/events.xlsx")
def report_events_xlsx(db: Session = Depends(get_db), role: str = Depends(get_role)):
    excel_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(
        build_workbook(db),
        media_type=excel_type,
        headers={"Content-Disposition": "attachment; filename=flight_systems_events.xlsx"},
    )


# Shows the things in the saved data that do not add up, as a list and as a short written report.
@app.get("/reports/data-check")
def report_data_check(db: Session = Depends(get_db), role: str = Depends(get_role)):
    problems = find_problems(db)
    return {"problems": problems, "report": write_problem_report(problems)}


# Starts a new shift of the diagnosis game. The causes of the problems are not sent to the player.
@app.post("/game/start")
def game_start(seed: int | None = None, role: str = Depends(get_role)):
    return start_shift(seed).view()


# Shows the manual pages, using the same text that "Ask the manual" searches.
@app.get("/game/manual")
def game_manual(role: str = Depends(get_role)):
    return manual_pages()


# Finds a shift by its id. Stops the request with a 404 error if it does not exist.
def get_shift_or_404(shift_id):
    shift = SHIFTS.get(shift_id)
    if shift is None:
        raise HTTPException(404, "shift not found")
    shift.update()
    return shift


# Finds one aircraft of a shift by its number, which starts at 1. Stops the request with a 404 error if it does not exist.
def get_game_or_404(shift_id, number):
    shift = get_shift_or_404(shift_id)
    if number < 1 or number > len(shift.games):
        raise HTTPException(404, "aircraft not found")
    return shift.games[number - 1]


# Stops the request with a 409 error if the case is already over, because nothing more can be done.
def check_game_is_running(game):
    if game.finished:
        raise HTTPException(409, "this case is already over")


# Shows the board of a shift: every aircraft and whether it has been dealt with.
@app.get("/game/{shift_id}")
def shift_show(shift_id: str, role: str = Depends(get_role)):
    return get_shift_or_404(shift_id).view()


# Returns the view of one aircraft together with the night clock. The clock is part of every answer, so the screen can show it.
def game_answer_view(shift_id, number, extra=None):
    shift = get_shift_or_404(shift_id)
    result = {**shift.games[number - 1].view(), "clock": shift.clock_view()}
    if extra:
        result.update(extra)
    return result


# Shows one aircraft: the evidence, the choices and, once the case is over, what really happened. Opening it starts the clock.
@app.get("/game/{shift_id}/{number}")
def game_show(shift_id: str, number: int, role: str = Depends(get_role)):
    game = get_game_or_404(shift_id, number)
    game.open()
    return game_answer_view(shift_id, number)


# Stops the clock for one aircraft when the player goes back to the fleet.
@app.post("/game/{shift_id}/{number}/leave")
def game_leave(shift_id: str, number: int, role: str = Depends(get_role)):
    get_game_or_404(shift_id, number).leave()
    return get_shift_or_404(shift_id).clock_view()


# Lets one step pass. This shows how the problem develops, but it costs points.
@app.post("/game/{shift_id}/{number}/wait")
def game_wait(shift_id: str, number: int, role: str = Depends(get_role)):
    game = get_game_or_404(shift_id, number)
    check_game_is_running(game)
    game.wait()
    return game_answer_view(shift_id, number, {"penalty": game.last_penalty})


# Checks the player's choice of cause and fix. A fix of "ground" lands the aircraft and needs no cause.
@app.post("/game/{shift_id}/{number}/answer")
def game_answer(shift_id: str, number: int, body: schemas.GameAnswerIn, role: str = Depends(get_role)):
    game = get_game_or_404(shift_id, number)
    check_game_is_running(game)
    allowed_fixes = [item for item in game.fix_ids] + ["ground"]
    if body.fix not in allowed_fixes or (body.fix != "ground" and body.cause not in CAUSES):
        raise HTTPException(400, "unknown cause or fix")
    result = game.answer(body.cause, body.fix)
    penalty = game.last_penalty if (not result["cause_right"] or not result["fix_right"]) else None
    return game_answer_view(shift_id, number, {"result": result, "penalty": penalty})


# Calculates the failure risk score of a device from its newest valid reading of each sensor.
# How the score is worked out is written in docs/risk_score_spec.md.
@app.get("/devices/{device_id}/risk")
def device_risk(device_id: int, db: Session = Depends(get_db), role: str = Depends(get_role)):
    get_device_or_404(db, device_id)

    values = {}
    for sensor_name in SENSORS:
        reading = (
            db.query(models.Reading)
            .filter(
                models.Reading.device_id == device_id,
                models.Reading.sensor == sensor_name,
                models.Reading.valid == True,
            )
            .order_by(models.Reading.id.desc())
            .first()
        )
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
