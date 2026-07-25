# The FuelSystem class represents the aircraft's fuel system and stores the fuel system's simulated sensor data.
# Contains methods to simulate different fuel system conditions.
class FuelSystem:

    # The following values represent the fuel system's initial operating conditions.
    # They are simulated starting values to demonstrate normal fuel system operation.
    def __init__(self):

        # Represents the current fuel level as a percentage.
        self.fuel_level = 75

        # Represents the minimum simulated fuel level allowed before the system is considered to have low fuel.
        # This is simply a project threshold and is not considered to be a specification for a real aircraft fuel system.
        self.min_fuel_level = 20

        # Represents fuel pressure measured in PSI (pounds per square inch).
        self.pressure = 80

        # Represents the fuel system's current overall status.
        self.status = "NORMAL"

    # This method simulates low fuel.
    def low_fuel(self):

        # Decrease the simulated fuel level below the minimum allowed fuel level.
        self.fuel_level = 15

        # Check whether the current fuel level is below the minimum simulated fuel level threshold.
        if self.fuel_level < self.min_fuel_level:
            self.status = "WARNING"

    # This method resets the fuel system to its original operation condition.
    def reset(self):

        # Returns the fuel level to the original simulated value.
        self.fuel_level = 75

        # Return the fuel system status to normal.
        self.status = "NORMAL"
