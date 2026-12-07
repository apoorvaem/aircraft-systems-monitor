# Tests for the root cause report.
from .conftest import ADMIN, VIEWER


# Creates a device and returns its id.
def make_device(client):
    return client.post("/devices", json={"name": "FSM-001"}, headers=ADMIN).json()["id"]


# With no open events there is nothing to report.
def test_no_report_without_events(client):
    device_id = make_device(client)
    assert client.get("/devices/" + str(device_id) + "/root-cause-report", headers=VIEWER).status_code == 404


# After an electrical fault the voltage should be named as the cause and the fuel pressure as affected.
def test_electrical_fault_is_named_as_the_cause(client):
    device_id = make_device(client)
    client.post(
        "/devices/" + str(device_id) + "/scenario", params={"name": "electrical_fault", "steps": 4}, headers=ADMIN
    )

    report = client.get("/devices/" + str(device_id) + "/root-cause-report", headers=VIEWER).json()
    assert report["probable_cause"]["sensor"] == "bus_voltage_v"
    assert report["probable_cause"]["affected_sensors"] == ["fuel_pressure_psi"]
    assert report["risk"]["score"] == 65
    assert "Page 3: Electrical Power Failure" == report["source"]
    assert "## Timeline" in report["markdown"]
    assert "## Evidence" in report["markdown"]


# If the fuel pressure is low but the voltage is normal, the fuel pressure itself is the cause.
def test_fuel_pressure_alone_is_its_own_cause(client):
    device_id = make_device(client)
    client.post(
        "/devices/" + str(device_id) + "/readings", json={"sensor": "fuel_pressure_psi", "value": 5}, headers=ADMIN
    )

    report = client.get("/devices/" + str(device_id) + "/root-cause-report", headers=VIEWER).json()
    assert report["probable_cause"]["sensor"] == "fuel_pressure_psi"
    assert report["probable_cause"]["affected_sensors"] == []
    assert report["source"] == "Page 4: Fuel Pressure Loss"


# If two unrelated sensors have problems, the one with the higher weight is the main cause and the other is listed.
def test_two_unrelated_problems_list_the_other_one(client):
    device_id = make_device(client)
    client.post(
        "/devices/" + str(device_id) + "/readings", json={"sensor": "engine_temp_c", "value": 110}, headers=ADMIN
    )
    client.post(
        "/devices/" + str(device_id) + "/readings", json={"sensor": "fuel_level_pct", "value": 5}, headers=ADMIN
    )

    report = client.get("/devices/" + str(device_id) + "/root-cause-report", headers=VIEWER).json()
    assert report["probable_cause"]["sensor"] == "engine_temp_c"
    assert report["other_possible_roots"] == ["fuel_level_pct"]


# A resolved event should not be part of the report, and an unknown device gives a 404.
def test_resolved_events_are_left_out_and_unknown_device(client):
    device_id = make_device(client)
    client.post(
        "/devices/" + str(device_id) + "/readings", json={"sensor": "engine_temp_c", "value": 110}, headers=ADMIN
    )
    event_id = client.get("/events", headers=VIEWER).json()[0]["id"]
    client.post("/events/" + str(event_id) + "/resolve", headers=ADMIN)

    assert client.get("/devices/" + str(device_id) + "/root-cause-report", headers=VIEWER).status_code == 404
    assert client.get("/devices/999/root-cause-report", headers=VIEWER).status_code == 404
