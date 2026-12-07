# Tests for the SQL queries, the data check and the Excel workbook.
import io
import os

from openpyxl import load_workbook

from app.data_check import find_problems, write_problem_report
from app.db import SessionLocal
from scripts.run_sql_reports import SQL_FOLDER, format_table, run_query
from .conftest import ADMIN, VIEWER


# Makes one aircraft with a power failure and one bad reading, so every report has something to show.
def make_faulty_aircraft(client):
    device_id = client.post("/devices", json={"name": "FSM-001"}, headers=ADMIN).json()["id"]
    client.post(
        "/devices/" + str(device_id) + "/scenario", params={"name": "electrical_fault", "steps": 4}, headers=ADMIN
    )
    client.post(
        "/devices/" + str(device_id) + "/readings", json={"sensor": "bus_voltage_v", "value": -5}, headers=ADMIN
    )
    return device_id


# Reads one of the query files from the sql folder.
def read_query(file_name):
    with open(os.path.join(SQL_FOLDER, file_name)) as file:
        return file.read()


# Every query file should run without an error, even when the tables are empty.
def test_every_sql_file_runs_on_an_empty_database(client):
    db = SessionLocal()
    for file_name in os.listdir(SQL_FOLDER):
        if file_name.endswith(".sql"):
            columns, rows = run_query(db, read_query(file_name))
            assert len(columns) > 0
    db.close()


# The events per device query should count the same events that the API lists.
def test_events_per_device_matches_the_api(client):
    make_faulty_aircraft(client)
    events = client.get("/events", headers=VIEWER).json()
    db = SessionLocal()
    columns, rows = run_query(db, read_query("events_per_device.sql"))
    db.close()
    assert rows[0][0] == "FSM-001"
    assert rows[0][1] == len(events)
    assert rows[0][2] + rows[0][3] == len(events)


# The invalid readings query should find the -5 volt reading, which is below the possible range.
def test_invalid_readings_query_finds_the_bad_reading(client):
    make_faulty_aircraft(client)
    db = SessionLocal()
    columns, rows = run_query(db, read_query("invalid_readings_by_sensor.sql"))
    db.close()
    voltage_row = [row for row in rows if row[0] == "bus_voltage_v"][0]
    assert voltage_row[2] == 1


# The table text should have a header and one line for each row.
def test_format_table_lines_up_columns():
    text = format_table(["name", "count"], [["FSM-001", 3]])
    assert text.split("\n")[0].startswith("name")
    assert "FSM-001" in text.split("\n")[1]
    assert format_table(["name"], []) == "(no rows)"


# With no aircraft, nothing is wrong. With a faulty aircraft the data check should mention the invalid reading.
def test_data_check_finds_problems(client):
    db = SessionLocal()
    assert find_problems(db) == []
    assert "nothing looks wrong" in write_problem_report([])
    make_faulty_aircraft(client)
    problems = find_problems(db)
    db.close()
    assert any("invalid bus_voltage_v" in problem for problem in problems)


# An aircraft with no readings should be reported.
def test_data_check_finds_an_aircraft_with_no_readings(client):
    client.post("/devices", json={"name": "FSM-009"}, headers=ADMIN)
    problems = client.get("/reports/data-check", headers=VIEWER).json()["problems"]
    assert "FSM-009 has no readings at all." in problems


# The workbook should open, have the three sheets, and use formulas for the summary instead of typed numbers.
def test_excel_workbook_has_sheets_and_formulas(client):
    make_faulty_aircraft(client)
    response = client.get("/reports/events.xlsx", headers=VIEWER)
    assert response.status_code == 200
    workbook = load_workbook(io.BytesIO(response.content))
    assert workbook.sheetnames == ["Summary", "Events", "Data check"]
    assert str(workbook["Summary"]["B6"].value).startswith("=COUNTIF")
    assert workbook["Events"].max_row == len(client.get("/events", headers=VIEWER).json()) + 1
    assert len(workbook["Summary"]._charts) == 1


# The workbook should still be made when there are no events.
def test_excel_workbook_with_no_data(client):
    response = client.get("/reports/events.xlsx", headers=VIEWER)
    assert response.status_code == 200
    assert load_workbook(io.BytesIO(response.content))["Events"].max_row == 1
