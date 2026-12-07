# Tests for the API.
from .conftest import ADMIN, VIEWER


# Creates a device to use in a test and returns its id.
def make_device(client):
    response = client.post("/devices", json={"name": "FSM-001"}, headers=ADMIN)
    assert response.status_code == 201
    return response.json()["id"]


# Sends one reading for a device.
def send_reading(client, device_id, sensor, value):
    return client.post(
        "/devices/" + str(device_id) + "/readings", json={"sensor": sensor, "value": value}, headers=ADMIN
    )


# The health check does not need an API key.
def test_health_does_not_need_a_key(client):
    assert client.get("/health").json() == {"status": "ok"}


# Every other endpoint should reject a missing or wrong key.
def test_api_key_is_required(client):
    assert client.get("/devices").status_code == 401
    assert client.get("/devices", headers={"X-API-Key": "wrong"}).status_code == 401


# A viewer is only allowed to read data.
def test_viewer_cannot_create_a_device(client):
    response = client.post("/devices", json={"name": "x"}, headers=VIEWER)
    assert response.status_code == 403


# Two devices cannot have the same name.
def test_duplicate_device_name_is_rejected(client):
    make_device(client)
    response = client.post("/devices", json={"name": "FSM-001"}, headers=ADMIN)
    assert response.status_code == 409


# A reading that is normal should not create an event.
def test_normal_reading_creates_no_event(client):
    device_id = make_device(client)
    response = send_reading(client, device_id, "engine_temp_c", 72)
    assert response.status_code == 201
    assert response.json()["valid"] is True
    assert client.get("/events", headers=VIEWER).json() == []


# An engine temperature of 110 is past the critical limit of 100.
def test_high_temperature_creates_a_critical_event(client):
    device_id = make_device(client)
    send_reading(client, device_id, "engine_temp_c", 110)

    events = client.get("/events", headers=VIEWER).json()
    assert len(events) == 1
    assert events[0]["severity"] == "critical"

    status = client.get("/devices/" + str(device_id) + "/status", headers=VIEWER).json()
    assert status["state"] == "critical"


# An engine temperature of 95 is past the warning limit of 90 but not the critical limit.
def test_temperature_between_the_limits_creates_a_warning(client):
    device_id = make_device(client)
    send_reading(client, device_id, "engine_temp_c", 95)
    events = client.get("/events", headers=VIEWER).json()
    assert events[0]["severity"] == "warning"


# A reading outside the sensor's range is saved as invalid and does not create an event.
def test_invalid_reading_is_saved_but_creates_no_event(client):
    device_id = make_device(client)
    response = send_reading(client, device_id, "bus_voltage_v", -5)
    assert response.json()["valid"] is False
    assert client.get("/events", headers=VIEWER).json() == []


# A sensor name that does not exist should be rejected.
def test_unknown_sensor_is_rejected(client):
    device_id = make_device(client)
    response = send_reading(client, device_id, "not_a_sensor", 1)
    assert response.status_code == 422


# After the only event is resolved the device should go back to ok.
def test_resolving_an_event_returns_the_device_to_ok(client):
    device_id = make_device(client)
    send_reading(client, device_id, "engine_temp_c", 110)

    event_id = client.get("/events", headers=VIEWER).json()[0]["id"]
    response = client.post("/events/" + str(event_id) + "/resolve", headers=ADMIN)
    assert response.json()["resolved"] is True

    status = client.get("/devices/" + str(device_id) + "/status", headers=VIEWER).json()
    assert status["state"] == "ok"


# Changing a threshold should change which readings create events.
def test_changing_a_threshold_changes_the_alerts(client):
    device_id = make_device(client)
    client.put("/thresholds/engine_temp_c", json={"warn_high": 60, "crit_high": 200}, headers=ADMIN)
    send_reading(client, device_id, "engine_temp_c", 72)
    events = client.get("/events", headers=VIEWER).json()
    assert events[0]["severity"] == "warning"


# A simulation with a fault on the engine temperature should create an alert and a critical status.
def test_simulation_with_a_fault_creates_an_alert(client):
    device_id = make_device(client)
    response = client.post(
        "/devices/" + str(device_id) + "/simulate",
        params={"ticks": 5, "seed": 1, "fault_sensor": "engine_temp_c", "fault_drift": 50},
        headers=ADMIN,
    )
    assert response.status_code == 201

    # 5 ticks of 5 sensors is 25 readings.
    assert len(response.json()) == 25

    events = client.get("/events", headers=VIEWER).json()
    assert any(event["sensor"] == "engine_temp_c" for event in events)

    status = client.get("/devices/" + str(device_id) + "/status", headers=VIEWER).json()
    assert status["state"] == "critical"


# The limit should control how many readings come back, and a device that does not exist should give a 404.
def test_reading_limit_and_missing_device(client):
    device_id = make_device(client)
    client.post("/devices/" + str(device_id) + "/simulate", params={"ticks": 10, "seed": 2}, headers=ADMIN)

    response = client.get("/devices/" + str(device_id) + "/readings", params={"limit": 5}, headers=VIEWER)
    assert len(response.json()) == 5
    assert client.get("/devices/999/readings", headers=VIEWER).status_code == 404


# The electrical fault scenario should cut the fuel pressure, so alerts appear for both sensors.
def test_electrical_fault_scenario_creates_alerts_on_several_sensors(client):
    device_id = make_device(client)
    response = client.post(
        "/devices/" + str(device_id) + "/scenario", params={"name": "electrical_fault", "steps": 4}, headers=ADMIN
    )
    assert response.status_code == 201

    events = client.get("/events", headers=VIEWER).json()
    sensors = [event["sensor"] for event in events]
    assert "bus_voltage_v" in sensors
    assert "fuel_pressure_psi" in sensors

    status = client.get("/devices/" + str(device_id) + "/status", headers=VIEWER).json()
    assert status["state"] == "critical"


# A normal flight creates no events. Triggering an engine overheat creates one.
def test_normal_scenario_is_quiet_and_a_trigger_creates_an_event(client):
    device_id = make_device(client)
    client.post("/devices/" + str(device_id) + "/scenario", params={"name": "normal", "steps": 3}, headers=ADMIN)
    assert client.get("/events", headers=VIEWER).json() == []

    client.post(
        "/devices/" + str(device_id) + "/scenario",
        params={"name": "normal", "trigger": "engine_overheat"},
        headers=ADMIN,
    )
    events = client.get("/events", headers=VIEWER).json()
    assert any(event["sensor"] == "engine_temp_c" for event in events)


# A scenario or a trigger that does not exist should be rejected.
def test_unknown_scenario_and_trigger_are_rejected(client):
    device_id = make_device(client)
    url = "/devices/" + str(device_id) + "/scenario"
    assert client.post(url, params={"name": "x"}, headers=ADMIN).status_code == 422
    assert client.post(url, params={"trigger": "x"}, headers=ADMIN).status_code == 422


# The React app runs on a different address, so the API must allow it to send requests from the browser.
def test_cors_allows_the_react_app(client):
    response = client.options(
        "/devices",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-api-key",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"

    # An address that is not on the list should not be allowed.
    other = client.options(
        "/devices", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"}
    )
    assert "access-control-allow-origin" not in other.headers
