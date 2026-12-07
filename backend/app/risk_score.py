# Imports the limits that each sensor uses from the simulator.
from .simulator import DEFAULT_THRESHOLDS

# How many points each sensor can add to the risk score. The weights add up to 100.
# The electrical system has the highest weight because the fuel pump depends on it.
WEIGHTS = {
    "bus_voltage_v": 30,
    "fuel_pressure_psi": 25,
    "engine_temp_c": 25,
    "fuel_level_pct": 15,
    "engine_rpm": 5,
}


# Decides whether a value is "critical", "warning" or "normal" by using the default limits of the sensor.
# The written specification for this is in docs/risk_score_spec.md.
def get_severity(sensor_name, value):
    limits = DEFAULT_THRESHOLDS[sensor_name]

    if "crit_high" in limits and value >= limits["crit_high"]:
        return "critical"
    if "crit_low" in limits and value <= limits["crit_low"]:
        return "critical"
    if "warn_high" in limits and value >= limits["warn_high"]:
        return "warning"
    if "warn_low" in limits and value <= limits["warn_low"]:
        return "warning"
    return "normal"


# Returns the level that belongs to a score.
def get_level(score):
    if score < 20:
        return "low"
    if score < 50:
        return "medium"
    return "high"


# Calculates the failure risk score from a dictionary of sensor names and values.
# A sensor that is missing from the dictionary has no valid reading, so it adds no points and is listed as unknown.
def calculate_risk(values):
    score = 0
    details = {}
    unknown = []

    for sensor_name, weight in WEIGHTS.items():
        if sensor_name not in values:
            unknown.append(sensor_name)
            continue

        severity = get_severity(sensor_name, values[sensor_name])

        points = 0
        if severity == "critical":
            points = weight
        elif severity == "warning":
            points = weight * 0.5

        score += points
        details[sensor_name] = {"value": values[sensor_name], "severity": severity, "points": points}

    # A power failure that has already cut the fuel pressure is worse than two separate problems.
    if (
        details.get("bus_voltage_v", {}).get("severity") == "critical"
        and details.get("fuel_pressure_psi", {}).get("severity") == "critical"
    ):
        score += 10

    score = round(min(score, 100), 1)
    return {"score": score, "level": get_level(score), "details": details, "unknown": unknown}
