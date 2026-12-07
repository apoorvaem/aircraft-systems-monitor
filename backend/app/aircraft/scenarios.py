# Stores information about aircraft operating scenarios.

# Represents one failure scenario with a name and a short description.
class Scenario:

    # Saves the name and the description of the scenario.
    def __init__(self, name, description):
        self.name = name
        self.description = description

# Normal aircraft operation.
NORMAL_FLIGHT = Scenario("Normal Flight", "Aircraft is operating under standard cruise conditions.")

# Aircraft operating at high altitude.
HIGH_ALTITUDE = Scenario("High Altitude Flight", "Aircraft is operating at increased altitude with reduced atmospheric pressure.")

# Engine stress testing.
ENGINE_STRESS = Scenario("Engine Stress Test", "Engine is operating under increased workload conditions.")

# Electrical System issue.
ELECTRICAL_FAULT = Scenario("Electrical Fault", "Aircraft is experiencing reduced electrical system performance.")



