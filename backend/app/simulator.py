# Imports math to check for invalid numbers and random to create the sensor noise.
import math
import random


# The Sensor class stores the details of one simulated sensor.
class Sensor:

    # Saves the details of the sensor.
    def __init__(self, name, unit, normal_value, noise, min_value, max_value):

        # The name of the sensor and the unit it is measured in.
        self.name = name
        self.unit = unit

        # The value the sensor normally reads.
        self.normal_value = normal_value

        # How much the value moves around the normal value from one reading to the next.
        self.noise = noise

        # The lowest and highest values the sensor could really measure.
        # A reading outside of this range is treated as a sensor fault.
        self.min_value = min_value
        self.max_value = max_value


# The normal values and limits below come from the original Aircraft Systems Monitor.
# They are simulated project values and are not specifications for a real aircraft.
SENSORS = {
    "engine_temp_c": Sensor("engine_temp_c", "C", 72, 1.0, -50, 300),
    "engine_rpm": Sensor("engine_rpm", "RPM", 3000, 20, 0, 8000),
    "fuel_level_pct": Sensor("fuel_level_pct", "%", 75, 0.2, 0, 100),
    "fuel_pressure_psi": Sensor("fuel_pressure_psi", "PSI", 80, 1.0, 0, 200),
    "bus_voltage_v": Sensor("bus_voltage_v", "V", 28, 0.1, 0, 40),
}

# The warning and critical limits that each sensor starts with.
DEFAULT_THRESHOLDS = {
    "engine_temp_c": {"warn_high": 90, "crit_high": 100},
    "engine_rpm": {"warn_high": 4500, "crit_high": 5500},
    "fuel_level_pct": {"warn_low": 20, "crit_low": 10},
    "fuel_pressure_psi": {"warn_low": 40, "crit_low": 10},
    "bus_voltage_v": {"warn_low": 26, "crit_low": 24},
}


# Corrects a raw sensor value by using a gain and an offset.
def calibrate(raw_value, offset=0, gain=1):
    return gain * raw_value + offset


# Checks whether a value is a real number that is inside the sensor's possible range.
def is_valid(sensor, value):
    if not math.isfinite(value):
        return False
    return sensor.min_value <= value <= sensor.max_value


# The Simulator class creates simulated sensor readings for one device.
class Simulator:

    # A number can be given so the same readings are made each time, which makes the tests repeatable.
    def __init__(self, seed=None):
        self.random = random.Random(seed)

        # Stores the faults that are active. Each fault is an amount added to a sensor's value.
        self.faults = {}

    # This method makes a sensor drift away from its normal value by the given amount.
    def inject_fault(self, sensor_name, drift):
        if sensor_name not in SENSORS:
            raise KeyError("unknown sensor: " + sensor_name)
        self.faults[sensor_name] = drift

    # This method removes every fault.
    def clear_faults(self):
        self.faults = {}

    # This method creates one reading for one sensor and returns the value and whether it is valid.
    def sample(self, sensor_name):
        sensor = SENSORS[sensor_name]

        # Adds random noise to the normal value, then adds the fault if the sensor has one.
        raw_value = self.random.gauss(sensor.normal_value, sensor.noise)
        raw_value = raw_value + self.faults.get(sensor_name, 0)

        value = round(calibrate(raw_value), 3)
        return value, is_valid(sensor, value)

    # This method creates one reading for every sensor.
    def step(self):
        readings = {}
        for sensor_name in SENSORS:
            readings[sensor_name] = self.sample(sensor_name)
        return readings
