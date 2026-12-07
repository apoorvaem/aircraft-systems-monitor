# Tests for the failure risk score and for the check that compares it with the independent version.
from app import risk_score
from app.risk_score import calculate_risk
from validation.compare_models import find_differences, make_test_cases
from .conftest import ADMIN, VIEWER

NORMAL = {"engine_temp_c": 72, "engine_rpm": 3000, "fuel_level_pct": 75, "fuel_pressure_psi": 80, "bus_voltage_v": 28}


# If every sensor is normal the score is 0.
def test_all_normal_gives_zero():
    result = calculate_risk(NORMAL)
    assert result["score"] == 0
    assert result["level"] == "low"


# A critical voltage alone adds the full 30 points.
def test_critical_voltage_alone_adds_30_points():
    values = dict(NORMAL, bus_voltage_v=20)
    assert calculate_risk(values)["score"] == 30


# A warning adds half of the weight. An engine temperature of 95 is a warning, so it adds 12.5.
def test_warning_adds_half_of_the_weight():
    values = dict(NORMAL, engine_temp_c=95)
    assert calculate_risk(values)["score"] == 12.5


# Critical voltage and critical fuel pressure together are 30 + 25 + 10 for the interaction, which is 65 and high.
def test_power_failure_with_no_fuel_pressure_adds_the_interaction():
    values = dict(NORMAL, bus_voltage_v=20, fuel_pressure_psi=0)
    result = calculate_risk(values)
    assert result["score"] == 65
    assert result["level"] == "high"


# The score never goes above 100, even if every sensor is critical.
def test_score_is_never_above_100():
    values = {"engine_temp_c": 150, "engine_rpm": 7000, "fuel_level_pct": 0, "fuel_pressure_psi": 0, "bus_voltage_v": 0}
    assert calculate_risk(values)["score"] == 100


# A sensor without a reading adds no points and is listed as unknown.
def test_missing_sensor_is_listed_as_unknown():
    result = calculate_risk({"bus_voltage_v": 20})
    assert result["score"] == 30
    assert "engine_temp_c" in result["unknown"]


# The two versions of the score should agree on every test case.
def test_app_and_independent_versions_agree():
    assert find_differences() == []


# The check should only be trusted if it really finds mistakes. Here a mistake is added on purpose.
# The limit test is changed from "at or above" to "above", so a value exactly on the limit gives a different score.
def test_the_check_finds_a_mistake_that_is_added_on_purpose(monkeypatch):
    def wrong_severity(sensor_name, value):
        limits = risk_score.DEFAULT_THRESHOLDS[sensor_name]
        if "crit_high" in limits and value > limits["crit_high"]:
            return "critical"
        if "crit_low" in limits and value <= limits["crit_low"]:
            return "critical"
        if "warn_high" in limits and value >= limits["warn_high"]:
            return "warning"
        if "warn_low" in limits and value <= limits["warn_low"]:
            return "warning"
        return "normal"

    monkeypatch.setattr(risk_score, "get_severity", wrong_severity)
    assert len(find_differences()) > 0


# There should be several thousand test cases, including every combination of normal, warning and critical.
def test_there_are_many_test_cases():
    assert len(make_test_cases()) > 5000


# The risk endpoint should use the newest valid reading of each sensor.
def test_risk_endpoint(client):
    device_id = client.post("/devices", json={"name": "FSM-001"}, headers=ADMIN).json()["id"]
    client.post(
        "/devices/" + str(device_id) + "/scenario", params={"name": "electrical_fault", "steps": 4}, headers=ADMIN
    )

    response = client.get("/devices/" + str(device_id) + "/risk", headers=VIEWER)
    assert response.status_code == 200
    assert response.json()["score"] == 65
    assert response.json()["level"] == "high"
    assert client.get("/devices/999/risk", headers=VIEWER).status_code == 404
