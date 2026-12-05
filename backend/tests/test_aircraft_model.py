# Tests that the original aircraft classes still behave the same way when they are used through the API.
from app.aircraft_model import AircraftModel


# A power failure should cut the fuel pressure, set the fuel system to critical and the engine to warning.
def test_power_failure_affects_the_other_systems():
    model = AircraftModel()
    model.trigger("power_failure")
    assert model.electrical_system.status == "CRITICAL"
    assert model.fuel_system.pressure == 0
    assert model.fuel_system.status == "CRITICAL"
    assert model.engine.status == "WARNING"


# Resetting should return every system to normal.
def test_reset_all_returns_everything_to_normal():
    model = AircraftModel()
    model.trigger("power_failure")
    model.trigger("reset_all")
    assert model.engine.status == "NORMAL"
    assert model.fuel_system.status == "NORMAL"
    assert model.electrical_system.status == "NORMAL"
    assert model.fuel_system.pressure == 80


# The electrical fault scenario lowers the voltage by 2 each step, so after 3 steps it is 22 V.
# That is below the 24 V minimum, so the fuel pressure should be cut.
def test_electrical_fault_scenario_cuts_fuel_pressure():
    model = AircraftModel()
    for step in range(3):
        model.step("electrical_fault")
    assert model.electrical_system.status == "CRITICAL"
    assert model.fuel_system.pressure == 0


# The engine stress scenario adds 5 degrees and 500 RPM each step.
def test_engine_stress_scenario_raises_temperature_and_rpm():
    model = AircraftModel()
    model.step("engine_stress")
    assert model.engine.temperature == 77
    assert model.engine.rpm == 3500
