# The Simulation class controls how aircraft systems behave under different scenarios.
class Simulation:

    # Creates a Simulation object that connects the current scenario with the aircraft systems.
    def __init__(
            self,
            scenario,
            engine,
            fuel_system,
            electrical_system
    ):
        # Stores the selected aircraft operating scenario.
        self.scenario = scenario

        # Stores the Engine object so the simulation is able to alter engine behavior.
        self.engine = engine

        # Stores the FuelSystem object so the simulation is able to alter fuel behavior.
        self.fuel_system = fuel_system

        # Stores the ElectricalSystem object so the simulation can modify electrical behavior.
        self.electrical_system = electrical_system


    # This method updates the aircraft system values based on the selected operating scenario.
    def update(self):

        # High altitude conditions can increase engine workload and require additional fuel consumption.
        if self.scenario.name == "High Altitude Flight":

            # Higher operating demand increases engine temperature.
            self.engine.temperature += 2

            # Additional fuel consumption reduces existing fuel level.
            self.fuel_system.fuel_level -= 1

        # Engine stress testing increases engine workload.
        elif self.scenario.name == "Engine Stress Test":

            # Reduced atmospheric conditions affect the engine's thermal performance.
            self.engine.temperature += 5

            # Increased engine output is represented by increased engine speed.
            self.engine.rpm += 500

        # Electrical faults reduce available electrical power.
        elif self.scenario.name == "Electrical Fault":

            # Voltage is decreased to represent less electrical performance.
            self.electrical_system.voltage -= 2
