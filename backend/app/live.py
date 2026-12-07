# Creates new readings for every aircraft by itself, so the dashboard keeps moving without anyone pressing a button.
# Most of the time the values only move around their normal value. Now and then an aircraft gets a problem that slowly gets worse,
# like a fuel leak. This makes alerts, risk scores and causes appear on their own. When the problem is over, its alerts are closed.
import random
from time import monotonic

from . import models
from .config import HOLD_SECONDS, KEEP_READINGS
from .simulator import SENSORS, Simulator

# The problems that can start. Each one is a sensor and how much more it drifts away from normal on every step,
# and how many steps the problem lasts.
PROBLEMS = [
    {"name": "fuel leak", "sensor": "fuel_level_pct", "per_step": -2.4, "steps": 28},
    {"name": "voltage drop", "sensor": "bus_voltage_v", "per_step": -0.5, "steps": 14},
    {"name": "engine heat", "sensor": "engine_temp_c", "per_step": 2.2, "steps": 16},
    {"name": "pump wear", "sensor": "fuel_pressure_psi", "per_step": -3.0, "steps": 22},
]

# How many steps the values take to come back to normal after a problem.
RECOVERY_STEPS = 3

# The chance that a problem starts on one aircraft at one step. One in 100 means about one problem every five minutes per aircraft.
CHANCE_OF_PROBLEM = 0.01


# The LiveSimulation class keeps a Simulator and the current problem for every aircraft.
class LiveSimulation:

    # Creates the random numbers for the live readings. A number can be given so the same readings are made each time.
    def __init__(self, seed=None):
        self.random = random.Random(seed)
        self.simulators = {}

        # For each device id: the problem, how many steps it has lasted, and how many recovery steps are left.
        self.problems = {}

        # For each device id: the time until which it is left alone because someone started a situation by hand.
        self.held_until = {}

    # This method leaves an aircraft alone for a while. It is called when someone starts a situation by hand.
    def hold(self, device_id, seconds=HOLD_SECONDS):
        self.held_until[device_id] = monotonic() + seconds
        self.problems.pop(device_id, None)
        if device_id in self.simulators:
            self.simulators[device_id].clear_faults()

    # This method gives every aircraft one new set of readings. save is the function that stores a reading.
    def tick(self, db, save):
        devices = db.query(models.Device).all()
        for device in devices:
            self.step_device(db, device, save)
        db.commit()

    # This method moves one aircraft forward by one step.
    def step_device(self, db, device, save):
        # An aircraft that is held keeps the situation that was started by hand.
        if device.id in self.held_until:
            if monotonic() < self.held_until[device.id]:
                return

            # The hold is over, so the aircraft recovers: the readings go back to normal and the alerts are closed.
            del self.held_until[device.id]
            self.close_alerts(db, device)

        if device.id not in self.simulators:
            self.simulators[device.id] = Simulator(self.random.randint(0, 10**6))
        simulator = self.simulators[device.id]
        state = self.problems.get(device.id)

        if state is None and self.random.random() < CHANCE_OF_PROBLEM:
            state = {"problem": self.random.choice(PROBLEMS), "age": 0, "recovery": RECOVERY_STEPS}
            self.problems[device.id] = state

        if state is not None:
            self.apply_problem(simulator, state)

        for sensor_name, result in simulator.step().items():
            save(db, device, sensor_name, result[0], commit=False)

        # When the aircraft is back to normal, the alerts of the problem are closed.
        if state is not None and state["age"] > state["problem"]["steps"] and state["recovery"] == 0:
            simulator.clear_faults()
            del self.problems[device.id]
            self.close_alerts(db, device)

        self.delete_old_readings(db, device)

    # This method sets how far the sensors have drifted for this step. During the recovery the drift shrinks to nothing.
    def apply_problem(self, simulator, state):
        problem = state["problem"]
        state["age"] += 1

        if state["age"] <= problem["steps"]:
            drift = problem["per_step"] * state["age"]
        else:
            state["recovery"] = max(0, state["recovery"] - 1)
            drift = problem["per_step"] * problem["steps"] * state["recovery"] / RECOVERY_STEPS

        simulator.inject_fault(problem["sensor"], drift)

        # A voltage that is too low also cuts the fuel pump, like in the original aircraft project.
        if problem["sensor"] == "bus_voltage_v" and SENSORS["bus_voltage_v"].normal_value + drift < 24:
            simulator.inject_fault("fuel_pressure_psi", -SENSORS["fuel_pressure_psi"].normal_value)
        elif problem["sensor"] == "bus_voltage_v":
            simulator.faults.pop("fuel_pressure_psi", None)

    # This method marks every open alert of the aircraft as resolved.
    def close_alerts(self, db, device):
        (
            db.query(models.Event)
            .filter(models.Event.device_id == device.id, models.Event.resolved == False)
            .update({"resolved": True})
        )

    # This method deletes the oldest readings of the aircraft once there are more than KEEP_READINGS.
    def delete_old_readings(self, db, device):
        oldest_to_keep = (
            db.query(models.Reading.id)
            .filter(models.Reading.device_id == device.id)
            .order_by(models.Reading.id.desc())
            .offset(KEEP_READINGS)
            .first()
        )
        if oldest_to_keep is not None:
            (
                db.query(models.Reading)
                .filter(models.Reading.device_id == device.id, models.Reading.id <= oldest_to_keep[0])
                .delete()
            )
