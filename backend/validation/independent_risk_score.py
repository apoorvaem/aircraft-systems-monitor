# A second version of the risk score, written only from docs/risk_score_spec.md.
# It does not import anything from the app, so a mistake in the app can not be copied here by accident.
# It is written in a different way on purpose: a table of rules instead of if statements.

# Each rule is (sensor, weight, warning test, critical test), where a test is a function of the value.
RULES = [
    ("engine_temp_c", 25, lambda v: v >= 90, lambda v: v >= 100),
    ("engine_rpm", 5, lambda v: v >= 4500, lambda v: v >= 5500),
    ("fuel_level_pct", 15, lambda v: v <= 20, lambda v: v <= 10),
    ("fuel_pressure_psi", 25, lambda v: v <= 40, lambda v: v <= 10),
    ("bus_voltage_v", 30, lambda v: v <= 26, lambda v: v <= 24),
]


# Returns (score, level) for a dictionary of sensor values.
def risk(values):
    total = 0.0
    critical_sensors = set()

    for sensor, weight, is_warning, is_critical in RULES:
        if sensor not in values:
            continue
        value = values[sensor]
        if is_critical(value):
            total += weight
            critical_sensors.add(sensor)
        elif is_warning(value):
            total += weight / 2

    if {"bus_voltage_v", "fuel_pressure_psi"} <= critical_sensors:
        total += 10

    total = round(min(total, 100.0), 1)

    if total >= 50:
        level = "high"
    elif total >= 20:
        level = "medium"
    else:
        level = "low"
    return total, level
