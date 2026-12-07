# Tests for the live simulation and the demo fleet.
from app import models
from app.db import SessionLocal
from app.live import PROBLEMS, LiveSimulation
from app.simulator import Simulator
from app.main import DEMO_FLEET, add_demo_fleet, save_reading
from tests.conftest import ADMIN, VIEWER


# Creates a device straight in the database and returns it together with the session.
def make_device(name="Test 1"):
    db = SessionLocal()
    device = models.Device(name=name)
    db.add(device)
    db.commit()
    return db, device


# Every tick should add one reading for each of the five sensors of each aircraft.
def test_a_tick_adds_one_reading_per_sensor(client):
    db, device = make_device()
    live = LiveSimulation(seed=1)
    live.tick(db, save_reading)
    live.tick(db, save_reading)
    assert db.query(models.Reading).filter(models.Reading.device_id == device.id).count() == 10
    db.close()


# A problem that is forced to start should push its sensor past the limit, so an alert is created.
def test_a_problem_creates_alerts(client):
    db, device = make_device()
    live = LiveSimulation(seed=1)
    live.problems[device.id] = {"problem": PROBLEMS[1], "age": 0, "recovery": 3}
    for step in range(12):
        live.tick(db, save_reading)
    events = db.query(models.Event).filter(models.Event.device_id == device.id).all()
    assert any(event.sensor == "bus_voltage_v" and event.severity == "critical" for event in events)

    # The voltage drop also cuts the fuel pump, so there are alerts for the fuel pressure too.
    assert any(event.sensor == "fuel_pressure_psi" for event in events)
    db.close()


# When a problem is over, the aircraft goes back to normal and its alerts are closed by themselves.
def test_the_alerts_are_closed_when_the_problem_is_over(client):
    db, device = make_device()
    live = LiveSimulation(seed=1)
    live.problems[device.id] = {"problem": PROBLEMS[1], "age": 0, "recovery": 3}
    for step in range(PROBLEMS[1]["steps"] + 6):
        live.tick(db, save_reading)

    assert device.id not in live.problems
    open_events = (
        db.query(models.Event).filter(models.Event.device_id == device.id, models.Event.resolved == False).count()
    )
    assert open_events == 0
    assert db.query(models.Event).filter(models.Event.device_id == device.id).count() > 0
    db.close()


# Only the newest readings are kept, so the database cannot grow forever.
def test_old_readings_are_deleted(client, monkeypatch):
    monkeypatch.setattr("app.live.KEEP_READINGS", 20)
    db, device = make_device()
    live = LiveSimulation(seed=1)
    for step in range(10):
        live.tick(db, save_reading)
    count = db.query(models.Reading).filter(models.Reading.device_id == device.id).count()
    assert count <= 21
    db.close()


# With the same number the readings are the same, so a run can be repeated. The database is emptied between the two runs.
def test_the_same_seed_gives_the_same_readings(client):
    results = []
    for run in range(2):
        db, device = make_device("Same seed")
        live = LiveSimulation(seed=5)
        live.simulators[device.id] = Simulator(3)
        for step in range(5):
            live.tick(db, save_reading)
        results.append([reading.value for reading in db.query(models.Reading).order_by(models.Reading.id)])
        db.query(models.Reading).delete()
        db.query(models.Event).delete()
        db.query(models.Device).delete()
        db.commit()
        db.close()
    assert results[0] == results[1]


# The demo fleet has four aircraft that each have a different numbered name, with earlier readings for the charts.
def test_the_demo_fleet_is_labelled_and_has_history(client):
    db = SessionLocal()
    add_demo_fleet(db)
    devices = db.query(models.Device).all()
    assert [device.name for device in devices] == DEMO_FLEET
    assert db.query(models.Reading).count() == len(DEMO_FLEET) * 40 * 5
    db.close()


# The front end can ask whether the live simulation is on. It is off in the tests.
def test_live_status(client):
    assert client.get("/live", headers=VIEWER).json() == {"enabled": False, "seconds": 3.0}


# The application has to start on a brand new database with the demo fleet turned on, like the first time someone runs it.
# This runs the real start up in a separate process, because the tests themselves turn the demo fleet off.
def test_the_app_starts_with_the_demo_fleet(tmp_path):
    import os
    import subprocess
    import sys

    environment = dict(os.environ, DATABASE_URL="sqlite:///" + str(tmp_path / "fresh.db"), FSM_SEED="1", FSM_LIVE="0")
    code = "from app.main import app, SessionLocal; from app import models; db = SessionLocal(); print(db.query(models.Device).count(), db.query(models.Reading).count())"
    result = subprocess.run(
        [sys.executable, "-c", code], env=environment, capture_output=True, text=True, cwd=os.getcwd()
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["4", "800"]


# An aircraft that someone started a situation on is left alone, so the situation stays visible.
def test_a_held_aircraft_is_not_changed(client):
    db, device = make_device()
    live = LiveSimulation(seed=1)
    live.hold(device.id, seconds=60)
    live.tick(db, save_reading)
    assert db.query(models.Reading).filter(models.Reading.device_id == device.id).count() == 0
    db.close()


# When the hold is over, the aircraft goes back to normal and the alerts that the situation made are closed.
def test_the_aircraft_recovers_after_the_hold(client, monkeypatch):
    db, device = make_device()
    live = LiveSimulation(seed=1)
    save_reading(db, device, "bus_voltage_v", 15)
    live.hold(device.id, seconds=60)
    assert db.query(models.Event).filter(models.Event.resolved == False).count() > 0

    monkeypatch.setattr("app.live.monotonic", lambda: 10**9)
    live.tick(db, save_reading)
    assert db.query(models.Event).filter(models.Event.resolved == False).count() == 0
    assert device.id not in live.held_until
    db.close()


# Starting a scenario through the API should hold the aircraft.
def test_running_a_scenario_holds_the_aircraft(client):
    from app.main import live as running_live

    device_id = client.post("/devices", json={"name": "Held"}, headers=ADMIN).json()["id"]
    client.post("/devices/" + str(device_id) + "/scenario", params={"name": "normal", "steps": 1}, headers=ADMIN)
    assert device_id in running_live.held_until
