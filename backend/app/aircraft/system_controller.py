# The SystemController class coordinates the different aircraft systems and manages their interactions.
# Represents the aircraft as a collection of connected systems.
class SystemController:

    # The following values represent the aircraft systems managed by the controller.
    def __init__(self, engine, fuel_system, electrical_system):

        # Represents the aircraft's engine system.
        self.engine = engine

        # Represents the aircraft's fuel system.
        self.fuel_system = fuel_system

        # Represents the aircraft's electrical system.
        self.electrical_system = electrical_system

    # This method checks whether the electrical system is providing enough power for the fuel system and engine to operate normally.
    def check_dependencies(self):

        # Check whether the electrical system is experiencing a critical power failure.
        if self.electrical_system.status == "CRITICAL":

            # Set the fuel pressure to zero since fuel pump is unable to receive electrical power.
            self.fuel_system.pressure = 0

            # Set the fuel system status to critical since the fuel system unable to maintain fuel pressure.
            self.fuel_system.status = "CRITICAL"

            # Set the engine status to warning because the engine is unable to receive adequate fuel.
            self.engine.status = "WARNING"

        # If the electrical system is operating normally, restore the individual systems to their normal states.
        else:

            # Return the fuel pressure to its original simulated value.
            self.fuel_system.pressure = 80

            # Return the fuel system status to normal.
            self.fuel_system.status = "NORMAL"

            # Return the engine status to normal.
            self.engine.status = "NORMAL"
