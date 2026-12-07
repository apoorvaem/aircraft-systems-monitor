# The ElectricalSystem class represents the aircraft's electrical system and stores the electrical system's simulated sensor data.
# Contains methods to simulate different electrical system conditions.
class ElectricalSystem:

    # The following values represent the electrical system's initial operating conditions.
    # They are simulated starting values to demonstrate normal electrical system operation.
    def __init__(self):

        # Represents the current electrical system voltage.
        self.voltage = 28

        # Represents the minimum simulated voltage allowed before the electrical system is considered to have a power failure.
        # This is a project threshold and is not a specification for a real aircraft electrical system.
        self.min_voltage = 24

        # Represents the electrical system's current overall status.
        self.status = "NORMAL"

    # This method simulates an electrical power failure.
    def power_failure(self):

        # Decreases the simulated voltage below the minimum allowed voltage.
        self.voltage = 20

        # Check whether the current voltage is below the minimum simulated voltage threshold.
        if self.voltage < self.min_voltage:
            self.status = "CRITICAL"

    # This method resets the electrical system to its original operating condtion.
    def reset(self):

        # Returns the voltage to the original simulated value.
        self.voltage = 28

        # Returns the electrical system status to normal.
        self.status = "NORMAL"
