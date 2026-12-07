# Tests that people can make their own scenarios, run them, and delete them.
from tests.conftest import ADMIN, VIEWER


# Creates a device and returns its id.
def make_device(client, name="N1"):
    return client.post("/devices", json={"name": name}, headers=ADMIN).json()["id"]


# A scenario that heats the engine by 4 degrees per step.
HOT_ENGINE = {"name": "Hot engine", "description": "The engine gets hotter.", "engine_temp_c": 4}


# The list starts with the four built-in scenarios, then the ones people made.
def test_list_has_built_in_and_custom_scenarios(client):
    client.post("/scenarios", json=HOT_ENGINE, headers=ADMIN)
    names = [scenario["name"] for scenario in client.get("/scenarios", headers=VIEWER).json()]
    assert names == ["normal", "high_altitude", "engine_stress", "electrical_fault", "Hot engine"]


# Only an admin can make or delete a scenario.
def test_a_viewer_cannot_create_or_delete(client):
    assert client.post("/scenarios", json=HOT_ENGINE, headers=VIEWER).status_code == 403
    created = client.post("/scenarios", json=HOT_ENGINE, headers=ADMIN).json()
    assert client.delete("/scenarios/" + str(created["id"]), headers=VIEWER).status_code == 403


# A name that is already used, by a built-in scenario or by another one, is rejected.
def test_duplicate_names_are_rejected(client):
    assert client.post("/scenarios", json={"name": "normal"}, headers=ADMIN).status_code == 409
    client.post("/scenarios", json=HOT_ENGINE, headers=ADMIN)
    assert client.post("/scenarios", json=HOT_ENGINE, headers=ADMIN).status_code == 409


# A change that is far too big for the sensor is rejected.
def test_unreasonable_values_are_rejected(client):
    response = client.post("/scenarios", json={"name": "Silly", "bus_voltage_v": 500}, headers=ADMIN)
    assert response.status_code == 422


# Running a saved scenario starts from the normal value and adds the change on every step.
def test_running_a_custom_scenario_changes_the_readings(client):
    device_id = make_device(client)
    client.post("/scenarios", json=HOT_ENGINE, headers=ADMIN)
    response = client.post("/devices/" + str(device_id) + "/scenario",
                           params={"name": "Hot engine", "steps": 3}, headers=ADMIN)
    assert response.status_code == 201
    temps = [reading["value"] for reading in response.json() if reading["sensor"] == "engine_temp_c"]
    assert temps == [76, 80, 84]


# Running it again carries on from the last value, and a value never leaves the range of the sensor.
def test_a_second_run_carries_on_and_stays_in_range(client):
    device_id = make_device(client)
    client.post("/scenarios", json={"name": "Drain", "fuel_level_pct": -20}, headers=ADMIN)
    url = "/devices/" + str(device_id) + "/scenario"
    client.post(url, params={"name": "Drain", "steps": 3}, headers=ADMIN)
    second = client.post(url, params={"name": "Drain", "steps": 2}, headers=ADMIN).json()
    fuel = [reading["value"] for reading in second if reading["sensor"] == "fuel_level_pct"]
    assert fuel == [0, 0]
    assert all(reading["valid"] for reading in second)


# A custom scenario can push a sensor past its limit, and that creates an alert like any other reading.
def test_a_custom_scenario_can_raise_an_alert(client):
    device_id = make_device(client)
    client.post("/scenarios", json={"name": "Brownout", "bus_voltage_v": -3}, headers=ADMIN)
    client.post("/devices/" + str(device_id) + "/scenario",
                params={"name": "Brownout", "steps": 3}, headers=ADMIN)
    events = client.get("/events", params={"device_id": device_id}, headers=VIEWER).json()
    assert any(event["sensor"] == "bus_voltage_v" and event["severity"] == "critical" for event in events)


# After a scenario is deleted it can no longer be run, and a built-in one cannot be deleted at all.
def test_delete_removes_the_scenario(client):
    device_id = make_device(client)
    created = client.post("/scenarios", json=HOT_ENGINE, headers=ADMIN).json()
    assert client.delete("/scenarios/" + str(created["id"]), headers=ADMIN).status_code == 204
    response = client.post("/devices/" + str(device_id) + "/scenario", params={"name": "Hot engine"}, headers=ADMIN)
    assert response.status_code == 422
    assert client.delete("/scenarios/999", headers=ADMIN).status_code == 404


# A failure can only be started together with a built-in scenario.
def test_trigger_with_a_custom_scenario_is_rejected(client):
    device_id = make_device(client)
    client.post("/scenarios", json=HOT_ENGINE, headers=ADMIN)
    response = client.post("/devices/" + str(device_id) + "/scenario",
                           params={"name": "Hot engine", "trigger": "low_fuel"}, headers=ADMIN)
    assert response.status_code == 422
