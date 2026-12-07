# Imports the original aircraft classes from the Aircraft Systems Monitor project.
from .aircraft.electrical_system import ElectricalSystem
from .aircraft.engine import Engine
from .aircraft.fuel_system import FuelSystem
from .aircraft.scenarios import ELECTRICAL_FAULT, ENGINE_STRESS, HIGH_ALTITUDE, NORMAL_FLIGHT
from .aircraft.simulation import Simulation
from .aircraft.system_controller import SystemController

# The scenarios that can be run, linked to the names the API uses for them.
SCENARIOS = {
    "normal": NORMAL_FLIGHT,
    "high_altitude": HIGH_ALTITUDE,
    "engine_stress": ENGINE_STRESS,
    "electrical_fault": ELECTRICAL_FAULT,
}

# One sentence for each scenario, so the front end can show what it does.
DESCRIPTIONS = {
    "normal": "Normal flight. The values stay steady.",
    "high_altitude": "High altitude. The engine runs hotter and uses more fuel.",
    "engine_stress": "Engine stress. The engine temperature and speed climb at every step.",
    "electrical_fault": "Electrical fault. The voltage drops at every step. This cuts the fuel pump, which then affects the engine.",
}

# The failures that can be started on purpose.
TRIGGERS = ["engine_overheat", "low_fuel", "power_failure", "reset_all"]


# The AircraftModel class connects the original aircraft classes to the API.
# It creates the engine, fuel system and electrical system and lets the API step them through a scenario.
class AircraftModel:

    # Creates the three aircraft systems and the controller that connects them.
    def __init__(self):
        self.engine = Engine()
        self.fuel_system = FuelSystem()
        self.electrical_system = ElectricalSystem()

        # The controller makes the systems depend on each other, such as the fuel pump needing electrical power.
        self.system_controller = SystemController(self.engine, self.fuel_system, self.electrical_system)

        self.simulation = Simulation(NORMAL_FLIGHT, self.engine, self.fuel_system, self.electrical_system)

    # This method starts one of the failures on purpose.
    def trigger(self, name):
        if name == "engine_overheat":
            self.engine.overheat()
        elif name == "low_fuel":
            self.fuel_system.low_fuel()
        elif name == "power_failure":
            self.electrical_system.power_failure()
        elif name == "reset_all":
            self.engine.reset()
            self.fuel_system.reset()
            self.electrical_system.reset()
        else:
            raise KeyError(name)

        # Checks whether the change affects the other systems.
        self.system_controller.check_dependencies()

    # This method moves the aircraft forward by one step of the chosen scenario.
    def step(self, scenario_name):
        self.simulation.scenario = SCENARIOS[scenario_name]
        self.simulation.update()

        # The electrical fault scenario lowers the voltage but never marks the system as critical.
        # If the voltage is below the minimum, mark it as critical here so the other systems react.
        if self.electrical_system.voltage < self.electrical_system.min_voltage:
            self.electrical_system.status = "CRITICAL"

        self.system_controller.check_dependencies()

    # This method returns the current value of every sensor.
    def readings(self):
        return {
            "engine_temp_c": float(self.engine.temperature),
            "engine_rpm": float(self.engine.rpm),
            "fuel_level_pct": float(self.fuel_system.fuel_level),
            "fuel_pressure_psi": float(self.fuel_system.pressure),
            "bus_voltage_v": float(self.electrical_system.voltage),
        }
