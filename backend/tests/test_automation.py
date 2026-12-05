# Tests for the CSV loader and the reports.
import os

from app.csv_loader import clean_rows
from app.reports import get_summary, write_events_csv, write_report
from .conftest import ADMIN, VIEWER

SAMPLE_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_data", "readings.csv")


# The sample file has 12 rows. 7 are good and 5 have problems that should be found.
def test_loader_splits_good_and_rejected_rows():
    good_rows, rejected_rows = clean_rows(SAMPLE_FILE)
    assert len(good_rows) == 7
    reasons = [reason for row_number, reason in rejected_rows]
    assert "duplicate row" in reasons
    assert "unknown sensor cabin_pressure" in reasons
    assert "value is not a number: abc" in reasons
    assert reasons.count("empty field") == 2


# A value outside the sensor's range is kept by the loader. It is flagged as invalid when it is saved.
def test_loader_keeps_values_that_are_out_of_range():
    good_rows, rejected_rows = clean_rows(SAMPLE_FILE)
    assert ("FSM-002", "fuel_level_pct", -4.0) in good_rows


# With no data the summary should be all zeros and the report should still be written.
def test_summary_and_report_with_no_data(client):
    response = client.get("/reports/summary", headers=VIEWER)
    assert response.status_code == 200
    assert response.json()["readings"] == 0
    assert "No events." in client.get("/reports/weekly", headers=VIEWER).text


# After a fault the summary should count the readings and events, and the CSV should list the events.
def test_summary_counts_readings_and_events(client):
    device_id = client.post("/devices", json={"name": "FSM-001"}, headers=ADMIN).json()["id"]
    client.post("/devices/" + str(device_id) + "/scenario", params={"name": "electrical_fault", "steps": 4}, headers=ADMIN)
    client.post("/devices/" + str(device_id) + "/readings", json={"sensor": "bus_voltage_v", "value": -5}, headers=ADMIN)

    summary = client.get("/reports/summary", headers=VIEWER).json()
    assert summary["readings"] == 21
    assert summary["invalid_readings"] == 1
    assert summary["events_by_severity"]["critical"] > 0
    assert "bus_voltage_v" in summary["events_by_sensor"]

    assert "Weekly report" in client.get("/reports/weekly", headers=VIEWER).text

    csv_text = client.get("/reports/events.csv", headers=VIEWER).text
    assert csv_text.startswith("id,device_id,sensor,severity,value,message,time,resolved")
    assert "bus_voltage_v" in csv_text


# The report endpoints need an API key.
def test_reports_need_a_key(client):
    assert client.get("/reports/summary").status_code == 401
    assert client.get("/reports/weekly").status_code == 401
