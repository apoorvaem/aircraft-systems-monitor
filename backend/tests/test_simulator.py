# Tests for the sensor simulator.
import math

from app.simulator import SENSORS, Simulator, calibrate, is_valid


# The same number should always create the same readings.
def test_same_seed_gives_same_readings():
    assert Simulator(seed=1).step() == Simulator(seed=1).step()


# Without any faults every reading should stay close to the sensor's normal value.
def test_readings_stay_near_normal_value_without_faults():
    simulator = Simulator(seed=7)
    for tick in range(200):
        for sensor_name, result in simulator.step().items():
            sensor = SENSORS[sensor_name]
            value, valid = result
            assert valid
            assert abs(value - sensor.normal_value) < 6 * sensor.noise


# A fault should push the engine temperature well above its normal value.
def test_fault_makes_the_sensor_drift():
    simulator = Simulator(seed=3)
    simulator.inject_fault("engine_temp_c", 50)
    value, valid = simulator.sample("engine_temp_c")
    assert value > SENSORS["engine_temp_c"].normal_value + 40


# Clearing the faults should bring the sensor back to normal.
def test_clearing_faults_restores_normal_values():
    simulator = Simulator(seed=3)
    simulator.inject_fault("engine_temp_c", 50)
    simulator.clear_faults()
    value, valid = simulator.sample("engine_temp_c")
    assert abs(value - 72) < 8


# A fault on a sensor that does not exist should be rejected.
def test_fault_on_unknown_sensor_is_rejected():
    simulator = Simulator()
    try:
        simulator.inject_fault("not_a_sensor", 1)
    except KeyError:
        return
    assert False, "expected a KeyError"


# Values outside the sensor's range, and values that are not real numbers, are invalid.
def test_validity_check():
    sensor = SENSORS["bus_voltage_v"]
    assert is_valid(sensor, 28)
    assert not is_valid(sensor, -3)
    assert not is_valid(sensor, math.nan)
    assert not is_valid(sensor, math.inf)


# Calibration should multiply by the gain and then add the offset.
def test_calibration():
    assert calibrate(10, offset=1, gain=2) == 21
