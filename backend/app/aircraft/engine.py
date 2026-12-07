# The Engine class represents the aircraft's engine and stores the engine's simulated sensor data.
# Contains methods to simulate different engine conditions.
class Engine:

    # The following values represent the engine's initial operating conditions.
    # They are simulated starting values to demonstrate normal engine operation.
    def __init__(self):

        # Represents engine temperature measured in degrees Celsius.
        self.temperature = 72

        # Represents maximum simulated engine temperature allowed before engine is considered overheated.
        # This is simply a project threshold and is not considered to be a specification for a real aircraft engine.
        self.max_temp = 100

        # Represents engine pressure measured in PSI (pounds per square inch).
        self.pressure = 82

        # Represents engine rotational speed in RPM (revolutions per minute).
        self.rpm = 3000
        self.status = "NORMAL"

    # The method simulates the engine overheating.
    def overheat(self):

        # Increase the simulated engine temperature above the maximum allowed temperature.
        self.temperature = 105

        # Check whether the current temperature exceeds the maximum simulated temperature threshold.
        if self.temperature > self.max_temp:
            self.status = "CRITICAL"

    # This method resets the engine to its original simulated operating condition.
    def reset(self):

        # Return the temperature to the original simulated value.
        self.temperature = 72

        # Return the engine status to normal.
        self.status = "NORMAL"
