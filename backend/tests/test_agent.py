# Tests for the agent and the approval of work orders.
from .conftest import ADMIN, VIEWER


# Creates a device and returns its id.
def make_device(client):
    return client.post("/devices", json={"name": "FSM-001"}, headers=ADMIN).json()["id"]


# Runs the electrical fault scenario so the device has several open events.
def make_electrical_problem(client, device_id):
    client.post("/devices/" + str(device_id) + "/scenario",
                params={"name": "electrical_fault", "steps": 4}, headers=ADMIN)


# With no open events the agent has nothing to do and should not create a work order.
def test_agent_does_nothing_when_there_are_no_events(client):
    device_id = make_device(client)
    response = client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN)
    assert response.status_code == 200
    assert client.get("/work-orders", headers=VIEWER).json() == []


# After an electrical fault the agent should draft a critical work order that starts with the voltage.
def test_agent_drafts_a_work_order_for_an_electrical_fault(client):
    device_id = make_device(client)
    make_electrical_problem(client, device_id)

    response = client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN)
    assert response.status_code == 201

    work_order = response.json()
    assert work_order["status"] == "draft"
    assert work_order["severity"] == "critical"
    assert work_order["description"].startswith("1. bus_voltage_v is critical")
    assert "Page 3: Electrical Power Failure" in work_order["sources"]


# The trace should show which tools the agent used.
def test_agent_records_the_tools_it_used(client):
    device_id = make_device(client)
    make_electrical_problem(client, device_id)

    work_order = client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN).json()
    tools = [step["tool"] for step in work_order["trace"]]
    assert tools[0] == "get_open_events"
    assert "get_latest_reading" in tools
    assert "search_manual" in tools


# Only one draft can wait for approval on a device.
def test_second_run_is_rejected_while_a_draft_is_waiting(client):
    device_id = make_device(client)
    make_electrical_problem(client, device_id)
    client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN)

    response = client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN)
    assert response.status_code == 409


# A draft only becomes approved when an admin approves it, and it cannot be decided twice.
def test_admin_can_approve_a_draft_once(client):
    device_id = make_device(client)
    make_electrical_problem(client, device_id)
    work_order_id = client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN).json()["id"]

    response = client.post("/work-orders/" + str(work_order_id) + "/approve", headers=ADMIN)
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["decided_time"] is not None

    assert client.post("/work-orders/" + str(work_order_id) + "/approve", headers=ADMIN).status_code == 409
    assert client.post("/work-orders/" + str(work_order_id) + "/reject", headers=ADMIN).status_code == 409


# A viewer must not be able to approve or reject a work order, or run the agent.
def test_viewer_cannot_approve_reject_or_run_the_agent(client):
    device_id = make_device(client)
    make_electrical_problem(client, device_id)
    work_order_id = client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN).json()["id"]

    assert client.post("/work-orders/" + str(work_order_id) + "/approve", headers=VIEWER).status_code == 403
    assert client.post("/work-orders/" + str(work_order_id) + "/reject", headers=VIEWER).status_code == 403
    assert client.post("/devices/" + str(device_id) + "/agent/run", headers=VIEWER).status_code == 403
    assert client.get("/work-orders", headers=VIEWER).json()[0]["status"] == "draft"


# After a rejection a new draft can be made, and the list can be filtered by status.
def test_reject_then_run_again_and_filter_by_status(client):
    device_id = make_device(client)
    make_electrical_problem(client, device_id)
    first_id = client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN).json()["id"]
    client.post("/work-orders/" + str(first_id) + "/reject", headers=ADMIN)

    second = client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN)
    assert second.status_code == 201

    rejected = client.get("/work-orders", params={"status": "rejected"}, headers=VIEWER).json()
    drafts = client.get("/work-orders", params={"status": "draft"}, headers=VIEWER).json()
    assert len(rejected) == 1 and len(drafts) == 1


# A device or a work order that does not exist should give a 404.
def test_missing_device_and_work_order(client):
    assert client.post("/devices/999/agent/run", headers=ADMIN).status_code == 404
    assert client.post("/work-orders/999/approve", headers=ADMIN).status_code == 404


# When several sensors have events, the voltage is handled first and each sensor has its own line.
def test_agent_handles_several_sensors(client):
    device_id = make_device(client)
    client.post("/devices/" + str(device_id) + "/readings",
                json={"sensor": "engine_temp_c", "value": 110}, headers=ADMIN)
    client.post("/devices/" + str(device_id) + "/readings",
                json={"sensor": "bus_voltage_v", "value": 20}, headers=ADMIN)

    work_order = client.post("/devices/" + str(device_id) + "/agent/run", headers=ADMIN).json()
    lines = work_order["description"].split("\n")
    assert lines[0].startswith("1. bus_voltage_v")
    assert lines[1].startswith("2. engine_temp_c")
    assert "Page 1: Engine Overheat" in work_order["sources"]
