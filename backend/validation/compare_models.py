# Compares the risk score in the app with the independent version and lists every difference.
# Run it from the backend folder with: python -m validation.compare_models
import itertools
import random

from app.risk_score import calculate_risk
from app.simulator import SENSORS

from .independent_risk_score import risk


# Collects the sets of sensor values that are used to compare the two versions.
def make_test_cases(random_count=5000, seed=1):
    cases = []

    # Every combination of "normal", "warning" and "critical" for the five sensors, using a typical value for each.
    typical = {
        "engine_temp_c": {"normal": 72, "warning": 95, "critical": 120},
        "engine_rpm": {"normal": 3000, "warning": 5000, "critical": 6000},
        "fuel_level_pct": {"normal": 75, "warning": 15, "critical": 5},
        "fuel_pressure_psi": {"normal": 80, "warning": 30, "critical": 0},
        "bus_voltage_v": {"normal": 28, "warning": 25, "critical": 20},
    }
    sensor_names = list(typical.keys())
    for states in itertools.product(["normal", "warning", "critical"], repeat=len(sensor_names)):
        cases.append({name: typical[name][state] for name, state in zip(sensor_names, states)})

    # Values exactly on each limit, just below it and just above it. Mistakes with > and >= show up here.
    limits = {
        "engine_temp_c": [90, 100],
        "engine_rpm": [4500, 5500],
        "fuel_level_pct": [20, 10],
        "fuel_pressure_psi": [40, 10],
        "bus_voltage_v": [26, 24],
    }
    for sensor_name, limit_list in limits.items():
        for limit in limit_list:
            for value in [limit - 0.001, limit, limit + 0.001]:
                case = {name: typical[name]["normal"] for name in sensor_names}
                case[sensor_name] = value
                cases.append(case)

    # Random values inside each sensor's possible range, and some cases with missing sensors.
    generator = random.Random(seed)
    for number in range(random_count):
        case = {}
        for name in sensor_names:
            sensor = SENSORS[name]
            if generator.random() < 0.1:
                continue
            case[name] = round(generator.uniform(sensor.min_value, sensor.max_value), 2)
        cases.append(case)

    return cases


# Runs both versions on every case and returns a list of the cases where they do not agree.
def find_differences(cases=None):
    if cases is None:
        cases = make_test_cases()

    differences = []
    for case in cases:
        app_result = calculate_risk(case)
        other_score, other_level = risk(case)
        if app_result["score"] != other_score or app_result["level"] != other_level:
            differences.append(
                {
                    "values": case,
                    "app": (app_result["score"], app_result["level"]),
                    "independent": (other_score, other_level),
                }
            )
    return differences


if __name__ == "__main__":
    all_cases = make_test_cases()
    found = find_differences(all_cases)
    print("Compared " + str(len(all_cases)) + " cases. Differences: " + str(len(found)))
    for difference in found[:10]:
        print(difference)
