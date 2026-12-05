# Flight Systems Monitor

A platform that **simulates** aircraft sensor telemetry, stores it in SQL, raises alerts when readings cross
thresholds, and serves everything through a REST API. **All data is simulated.** This is a learning and
portfolio project, not certified avionics software.

Status: back end parts A1 to A3 done (simulator, SQL, REST API, tests, CI). In progress: retrieval assistant,
agent, evaluation, front end (see the plan).

## Quick start

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload        # SQLite file, no setup
# open http://localhost:8000/docs
```

With PostgreSQL: `docker compose up --build` (API on :8000).

## Try it

Send the key in the `X-API-Key` header: `admin-demo-key` (read and write) or `viewer-demo-key` (read only).
These are demo keys; set `FSM_ADMIN_KEY` and `FSM_VIEWER_KEY` for anything real.

```bash
H='X-API-Key: admin-demo-key'
curl -X POST localhost:8000/devices -H "$H" -H 'content-type: application/json' -d '{"name":"FSM-001"}'
# 5 ticks of simulated data with an engine-temperature fault injected
curl -X POST "localhost:8000/devices/1/simulate?ticks=5&seed=1&fault_sensor=engine_temp_c&fault_drift=50" -H "$H"
curl localhost:8000/devices/1/status -H "$H"      # state: critical
curl localhost:8000/events -H "$H"
```

## API

| Method and path | Role | What it does |
| --- | --- | --- |
| GET /health | none | liveness check |
| POST, GET /devices | admin, viewer | create and list devices |
| POST, GET /devices/{id}/readings | admin, viewer | add and list readings (validated, alerts raised) |
| GET /devices/{id}/status | viewer | ok, warning or critical, plus latest values |
| POST /devices/{id}/simulate | admin | generate noisy simulated readings, optional fault |
| POST /devices/{id}/scenario | admin | step the original aircraft model (normal, high_altitude, engine_stress, electrical_fault) with optional trigger; power failure cascades to fuel and engine |
| GET /events, POST /events/{id}/resolve | viewer, admin | alerts |
| GET, PUT /thresholds | viewer, admin | per-sensor warning and critical limits |

## Design notes

- `app/aircraft/` holds my original Aircraft Systems Monitor classes (engine, fuel, electrical, system controller, scenarios) unchanged; `app/aircraft_model.py` drives them from the API. Sensor nominals and thresholds are those project values, not real aircraft specifications.
- `app/simulator.py`: noisy sensors with a calibration step, validity checks and faults that can be added on purpose; a seed makes the tests repeatable.
- `app/alerts.py`: compares a reading with a sensor's threshold and returns critical, warning or nothing.
- Invalid readings (outside the sensor's physical range) are stored and flagged but never raise alerts.
- SQLAlchemy 2 models run on SQLite locally and PostgreSQL in Docker.

## Tests

```bash
cd backend && python -m pytest -q
```
