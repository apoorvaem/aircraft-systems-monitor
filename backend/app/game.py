# The Nighthawk game. A night shift has four aircraft, and each aircraft has a hidden problem.
# The player reads the evidence and the manual, picks the cause and a repair, and races the night clock.
# Everything here is kept in memory and never touches the database,
# so playing does not change the real fleet, its alerts or its reports.
import random
import time
import uuid
from types import SimpleNamespace

from .alerts import check_reading
from .retrieval import ManualSearch
from .simulator import DEFAULT_THRESHOLDS, SENSORS

# The clock of the night shift is measured in minutes after midnight. The shift starts at 2:00 AM and the first flights leave at 6:00 AM.
START_CLOCK = 120
DAWN = 360

# Finishing every aircraft before this time earns the rank of Chief. Finishing before dawn earns Technician.
CHIEF_BEFORE = 300

# What each action adds to the clock, in minutes.
WAIT_MINUTES = 10
WRONG_ANSWER_MINUTES = 30
GROUND_MINUTES = 120

# One minute of real time counts as this many minutes on the night clock.
CLOCK_MINUTES_PER_REAL_MINUTE = 10

# Time between two actions is only counted up to this many real seconds, so leaving the page open does not burn the whole night.
IDLE_LIMIT_SECONDS = 120

# How many wrong answers the player can give on one aircraft before the case is over.
MAX_WRONG_ANSWERS = 3

# How many steps of readings the aircraft already has when the case starts. One step is ten minutes on the clock.
START_STEPS = 6

# How many steps the readings need to come back to normal after the right fix.
RECOVERY_STEPS = 3

# A sensor counts as moved when it is this many times its normal noise away from its normal value.
MOVED_NOISE_FACTOR = 4

# The four aircraft of the fleet. They are always the same, and every shift they get a different problem.
FLEET = ["Heron 417", "Merlin 238", "Raven 906", "Osprey 351"]

# The things the player can pick as the cause of the problem.
CAUSES = {
    "power_unit": "The power unit is failing",
    "fuel_pump": "The fuel pump is worn out",
    "fuel_line": "The fuel line is leaking",
    "engine_heat": "The engine is overheating",
    "sensor_fault": "The voltage sensor is giving a false reading",
    "clogged_filter": "The fuel filter is clogged",
}

# The things the player can do about it.
FIXES = {
    "reset_power": "Reset the power unit",
    "replace_pump": "Replace the fuel pump",
    "patch_line": "Patch the fuel line",
    "cool_engine": "Cut engine speed and let it cool",
    "top_up": "Top up the fuel",
    "replace_sensor": "Replace the voltage sensor",
    "replace_filter": "Replace the fuel filter",
}

# The problems that can happen. Each night uses four of them. For each one: the cause and the fix that are right, two fixes that are tempting but wrong,
# and how each sensor drifts. A drift is (the step it starts at, how much it changes on every step after that).
# The story and the two answers are only shown after the case is over.
CASES = {
    "power_failure": {
        "cause": "power_unit",
        "fix": "reset_power",
        "wrong_fixes": ["replace_pump", "top_up"],
        "manual_page": "Electrical Power Failure",
        "drifts": {"bus_voltage_v": (1, -1.6)},
        "power_cut": True,
        "crew_report": "The cabin lights dimmed during the climb. After landing, the fuel pressure warning came on.",
        "story": "The power unit started to fail. The electrical power fell first. The fuel pump runs on electrical power, "
        "so once the power was too low the pump stopped and the fuel pump pressure dropped to zero. "
        "The pump looked like the problem, but it was only the first thing to suffer.",
        "first": "Electrical power moved first. It was already falling before the fuel pump pressure dropped.",
        "depends": "The fuel pump depends on electrical power, so the pump pressure fell because of the power.",
    },
    "pump_wear": {
        "cause": "fuel_pump",
        "fix": "replace_pump",
        "wrong_fixes": ["reset_power", "patch_line"],
        "manual_page": "Fuel Pressure Loss",
        "drifts": {"fuel_pressure_psi": (1, -11)},
        "crew_report": "The engine ran rough for a moment on takeoff. The fuel pressure gauge read low for the whole flight.",
        "story": "The fuel pump wore out and slowly lost pressure. The electrical power stayed normal the whole time, "
        "which is what points to the pump itself and not to the power unit. The fuel level stayed normal too, so no fuel was being lost.",
        "first": "Fuel pump pressure was the only sensor that moved.",
        "depends": "The pump depends on electrical power, but the power stayed normal, so the power is not the cause.",
    },
    "fuel_leak": {
        "cause": "fuel_line",
        "fix": "patch_line",
        "wrong_fixes": ["top_up", "replace_pump"],
        "manual_page": "Low Fuel Level",
        "drifts": {"fuel_level_pct": (1, -9)},
        "crew_report": "The fuel gauge dropped faster than the flight plan said it should. Everything else felt normal.",
        "story": "A fuel line was leaking, so the fuel level kept falling much faster than the engine uses fuel. "
        "The fuel pump pressure stayed normal, so the pump was fine. Topping up the fuel would only give the leak more fuel to lose.",
        "first": "Fuel level moved first, and it was the only sensor that moved.",
        "depends": "Nothing else depends on the fuel level yet, but the engine will stop if the fuel runs out.",
    },
    "engine_heat": {
        "cause": "engine_heat",
        "fix": "cool_engine",
        "wrong_fixes": ["reset_power", "replace_pump"],
        "manual_page": "Engine Overheat",
        "drifts": {"engine_temp_c": (1, 5), "engine_rpm": (1, 180)},
        "crew_report": "The engine ran loud and hot in the climb, so the crew eased off the power.",
        "story": "The engine was working too hard. Its speed climbed, and its temperature climbed with it. "
        "The manual says to reduce the engine workload first, and only then let it cool.",
        "first": "Engine temperature and engine speed rose together, so the engine itself is working too hard.",
        "depends": "The other systems were fine. They did not cause this and they were not affected.",
    },
    "sensor_fault": {
        "cause": "sensor_fault",
        "fix": "replace_sensor",
        "wrong_fixes": ["reset_power", "replace_pump"],
        "manual_page": "Voltage Sensor Check",
        "drifts": {"bus_voltage_v": (1, -2.0)},
        "crew_report": "The voltage warning light came on in the climb, but the lights and all the equipment kept working normally.",
        "story": "The voltage sensor was giving a false reading. The reading fell, but the fuel pump kept its full pressure. "
        "The pump stops when the electrical power is really too low, so the power was fine all along. "
        "Resetting the power unit would have changed nothing.",
        "first": "Electrical power moved first, and it was the only sensor that moved.",
        "depends": "The fuel pump depends on electrical power. Its pressure stayed normal, so the power was fine and the reading was false.",
    },
    "clogged_filter": {
        "cause": "clogged_filter",
        "fix": "replace_filter",
        "wrong_fixes": ["replace_pump", "patch_line"],
        "manual_page": "Clogged Fuel Filter",
        "drifts": {"fuel_pressure_psi": (1, -9), "engine_rpm": (2, -70)},
        "crew_report": "The engine was slow to pick up speed on takeoff, and the fuel pressure gauge read low.",
        "story": "The fuel filter was clogged. The fuel pressure fell first because the filter blocked the flow. "
        "A little later the engine ran short of fuel and its speed dropped. A worn pump lowers the pressure on its own, "
        "without touching the engine speed. The pump was working, so replacing it would not have helped.",
        "first": "Fuel pump pressure moved first, and then the engine speed fell.",
        "depends": "The engine depends on the fuel flow. When the filter blocked it, the engine speed fell. That is the difference from a worn pump.",
    },
}

# The shifts that are running. Only the newest ones are kept so the memory does not grow forever.
SHIFTS = {}
MAX_SHIFTS = 100


# Returns the real time in seconds. The tests replace this function, so time can be controlled exactly.
def real_seconds():
    return time.monotonic()


# Turns minutes after midnight into text like 2:00 AM.
def clock_text(minutes):
    whole = int(minutes)
    hour = whole // 60 % 24
    suffix = "AM" if hour < 12 else "PM"
    return str(hour % 12 or 12) + ":" + str(whole % 60).zfill(2) + " " + suffix


# The Game class represents one aircraft: the hidden problem, the readings so far, and the time it has cost.
class Game:

    # Sets up one problem on one aircraft and creates the first readings. A number can be given so the same readings are made each time.
    def __init__(self, case_id, seed=None, call_sign="Heron 417", get_clock=None):
        self.random = random.Random(seed)
        self.case_id = case_id
        self.case = CASES[case_id]
        self.call_sign = call_sign
        self.wrong_answers = 0
        self.finished = False

        # Either "solved", "grounded", "failed" or "out_of_time" once the case is over.
        self.outcome = None

        # The shift gives the clock. A game on its own has a clock that has not moved.
        self.get_clock = get_clock or (lambda: START_CLOCK)
        self.finished_clock = None

        # The minutes spent investigating and the minutes added by waiting and mistakes.
        self.investigation_minutes = 0
        self.penalty_minutes = 0
        self.log = []
        self.last_penalty = None

        # Set to the real time while the player has this case open, and None otherwise.
        self.active_since = None
        self.history = []

        # The right fix and the two wrong ones are always shown in the same order for one aircraft.
        self.fix_ids = [self.case["fix"]] + self.case["wrong_fixes"]
        self.random.shuffle(self.fix_ids)

        for step in range(START_STEPS):
            self.add_step()

    # Returns the minutes that the player has been looking at this case since the last action, never more than the idle limit.
    def running_minutes(self):
        if self.active_since is None:
            return 0
        seconds = min(real_seconds() - self.active_since, IDLE_LIMIT_SECONDS)
        return seconds * CLOCK_MINUTES_PER_REAL_MINUTE / 60

    # Adds the time since the last action to the minutes spent investigating, and starts counting again from now.
    def count_time(self):
        self.investigation_minutes += self.running_minutes()
        if self.active_since is not None:
            self.active_since = real_seconds()

    # Called when the player opens this case. The clock runs while it is open.
    def open(self):
        if self.finished:
            return
        self.count_time()
        self.active_since = real_seconds()

    # Called when the player leaves this case. The clock stops running for it.
    def leave(self):
        self.count_time()
        self.active_since = None

    # This method works out one reading for one sensor at one step. The drift grows on every step after it starts.
    def make_reading(self, sensor_name, step):
        sensor = SENSORS[sensor_name]
        value = sensor.normal_value + self.random.gauss(0, sensor.noise)

        if sensor_name in self.case["drifts"]:
            start, per_step = self.case["drifts"][sensor_name]
            value += per_step * max(0, step - start)
        return value

    # This method adds one more step of readings while the problem is going on. One step is ten minutes.
    def add_step(self):
        step = len(self.history)
        readings = {}
        for sensor_name, sensor in SENSORS.items():
            value = self.make_reading(sensor_name, step)
            readings[sensor_name] = min(sensor.max_value, max(sensor.min_value, value))

        # When the electrical power really is too low the fuel pump has no power. A false voltage reading does not stop the pump.
        if self.case.get("power_cut") and readings["bus_voltage_v"] < 24:
            readings["fuel_pressure_psi"] = 0

        self.history.append(
            {"step": step, "phase": "problem", "readings": {name: round(value, 1) for name, value in readings.items()}}
        )

    # This method adds the steps where the readings come back to normal after the right fix.
    def add_recovery(self):
        last = dict(self.history[-1]["readings"])
        for number in range(1, RECOVERY_STEPS + 1):
            readings = {}
            for sensor_name, sensor in SENSORS.items():
                value = last[sensor_name] + (sensor.normal_value - last[sensor_name]) * number / RECOVERY_STEPS
                readings[sensor_name] = round(value, 1)
            self.history.append({"step": len(self.history), "phase": "recovery", "readings": readings})

    # Adds minutes to the clock and writes down why. This is what the player is told about.
    def add_penalty(self, minutes, reason):
        self.penalty_minutes += minutes
        self.log.append({"minutes": minutes, "reason": reason})
        self.last_penalty = {"minutes": minutes, "reason": reason}

    # This method lets ten minutes pass without doing anything. The problem gets worse.
    def wait(self):
        self.count_time()
        self.add_step()
        self.add_penalty(WAIT_MINUTES, "You ran another test")

    # This method checks the player's cause and fix. It returns what was right and wrong.
    def answer(self, cause, fix):
        self.count_time()

        # Grounding the aircraft needs no cause. It is safe, but the problem is not fixed.
        if fix == "ground":
            self.add_penalty(GROUND_MINUTES, "You handed the aircraft to heavy maintenance")
            self.finish("grounded")
            return {"cause_right": False, "fix_right": False, "grounded": True}

        cause_right = cause == self.case["cause"]
        fix_right = fix == self.case["fix"]

        if cause_right and fix_right:
            self.add_recovery()
            self.finish("solved")
            return {"cause_right": True, "fix_right": True}

        # A wrong answer adds half an hour, and the problem keeps getting worse for that time.
        self.wrong_answers += 1
        self.add_penalty(WRONG_ANSWER_MINUTES, "Wrong answer, the fault got worse")
        for number in range(WRONG_ANSWER_MINUTES // 10):
            self.add_step()

        if self.wrong_answers >= MAX_WRONG_ANSWERS:
            self.finish("failed")
        return {"cause_right": cause_right, "fix_right": fix_right}

    # This method ends the case and writes down what the clock said at that moment.
    # An aircraft that is fixed after first light has missed its flight, so it ends as "out_of_time". The clock never shows more than first light.
    def finish(self, outcome):
        clock = self.get_clock()
        if outcome == "solved" and clock > DAWN:
            outcome = "out_of_time"
        self.finished = True
        self.outcome = outcome
        self.active_since = None
        self.finished_clock = min(clock, DAWN)

    # Works out whether each sensor of the newest step is normal, needs a check or needs action now.
    def latest_states(self):
        states = {}
        for sensor_name, value in self.history[-1]["readings"].items():
            limits = SimpleNamespace(warn_high=None, crit_high=None, warn_low=None, crit_low=None)
            for limit_name, limit in DEFAULT_THRESHOLDS[sensor_name].items():
                setattr(limits, limit_name, limit)
            states[sensor_name] = check_reading(limits, value) or "ok"
        return states

    # Finds the first step where a sensor was clearly away from normal and stayed away. Returns None if it never moved.
    def step_it_moved(self, sensor_name):
        sensor = SENSORS[sensor_name]
        far = MOVED_NOISE_FACTOR * sensor.noise
        values = [item["readings"][sensor_name] for item in self.history if item["phase"] == "problem"]
        for index, value in enumerate(values):
            if abs(value - sensor.normal_value) > far and (
                index + 1 == len(values) or abs(values[index + 1] - sensor.normal_value) > far
            ):
                return index
        return None

    # Builds the evidence table: one row per sensor, with the sensors that moved first at the top.
    # Sensors that moved at the same step share the same order number, and sensors that never moved come last.
    def evidence(self):
        states = self.latest_states()
        rows = []
        for sensor_name, sensor in SENSORS.items():
            now = self.history[-1]["readings"][sensor_name]
            limits = DEFAULT_THRESHOLDS[sensor_name]
            rows.append(
                {
                    "sensor": sensor_name,
                    "now": now,
                    "normal": sensor.normal_value,
                    "change": round(now - sensor.normal_value, 1),
                    "moved_at": self.step_it_moved(sensor_name),
                    "state": states[sensor_name],
                    "warn_limit": limits.get("warn_high", limits.get("warn_low")),
                    "crit_limit": limits.get("crit_high", limits.get("crit_low")),
                    "values": [item["readings"][sensor_name] for item in self.history],
                }
            )

        moved_steps = sorted(set(row["moved_at"] for row in rows if row["moved_at"] is not None))
        for row in rows:
            row["order"] = None if row["moved_at"] is None else moved_steps.index(row["moved_at"]) + 1

        rows.sort(key=lambda row: (row["moved_at"] is None, row["moved_at"] or 0, -abs(row["change"])))
        return rows

    # Returns the list of everything that cost time, with the time spent investigating first.
    def time_log(self):
        entries = []
        if round(self.investigation_minutes) > 0:
            entries.append({"minutes": round(self.investigation_minutes), "reason": "Time spent investigating"})
        return entries + self.log

    # This method returns everything the player is allowed to see. The cause is never in here until the case is over.
    def view(self):
        result = {
            "call_sign": self.call_sign,
            "crew_report": self.case["crew_report"],
            "attempts_left": MAX_WRONG_ANSWERS - self.wrong_answers,
            "finished": self.finished,
            "outcome": self.outcome,
            "finished_at": clock_text(self.finished_clock) if self.finished_clock is not None else None,
            "evidence": self.evidence(),
            "steps": len(self.history),
            "flight_steps": START_STEPS,
            "causes": [{"id": key, "label": label} for key, label in CAUSES.items()],
            "fixes": [{"id": key, "label": FIXES[key]} for key in self.fix_ids],
            "costs": {"wait": WAIT_MINUTES, "wrong_answer": WRONG_ANSWER_MINUTES, "ground": GROUND_MINUTES},
            "time_log": self.time_log(),
        }
        if self.finished:
            result["debrief"] = self.debrief()
        return result

    # This method explains what really happened. It is only used once the case is over.
    def debrief(self):
        manual_text = ""
        for page in manual_pages():
            if page["title"] == self.case["manual_page"]:
                manual_text = "\n\n".join(text for text in page["paragraphs"] if not text.startswith("SIMULATED"))

        return {
            "right_cause": CAUSES[self.case["cause"]],
            "right_repair": FIXES[self.case["fix"]],
            "story": self.case["story"],
            "three_questions": [
                {"question": "What Moved First?", "answer": self.case["first"]},
                {"question": "What Depends on It?", "answer": self.case["depends"]},
                {
                    "question": "What Does the Manual Say?",
                    "answer": manual_text.strip(),
                    "page": self.case["manual_page"],
                },
            ],
            "total_minutes": round(self.investigation_minutes + self.penalty_minutes),
        }


# The Shift class represents one night shift: the four aircraft of the fleet, each with a different problem, and the night clock.
class Shift:

    # Picks the four problems for the night. A number can be given so the same night is made each time.
    def __init__(self, seed=None):
        self.random = random.Random(seed)
        self.id = uuid.uuid4().hex[:8]

        # Four different problems are picked at random from all of them. The aircraft are always the same four.
        case_ids = list(CASES)
        self.random.shuffle(case_ids)
        case_ids = case_ids[: len(FLEET)]

        # Set to true when the clock reaches first light. The night is over then and the clock stops at 6:00 AM.
        self.closed = False
        self.games = []
        for case_id, name in zip(case_ids, FLEET):
            self.games.append(Game(case_id, self.random.randint(0, 10**6), name, self.clock_minutes))

    # Returns the time on the night clock, in minutes after midnight.
    def clock_minutes(self):
        if self.closed:
            return DAWN
        total = START_CLOCK
        for game in self.games:
            total += game.investigation_minutes + game.penalty_minutes + game.running_minutes()
        return total

    # Ends the night when the clock reaches first light. Every aircraft that is still open does not fly.
    def update(self):
        if self.closed or self.clock_minutes() < DAWN:
            return
        self.closed = True
        for game in self.games:
            if not game.finished:
                game.count_time()
                game.finish("out_of_time")

    # Returns the clock for the screen: the time now, and whether it is running because a case is open.
    def clock_view(self):
        self.update()
        return {
            "minutes": round(self.clock_minutes(), 1),
            "text": clock_text(self.clock_minutes()),
            "running": any(game.active_since is not None for game in self.games),
            "minutes_per_second": CLOCK_MINUTES_PER_REAL_MINUTE / 60,
            "start": START_CLOCK,
            "dawn": DAWN,
        }

    # Returns true when every aircraft has been dealt with.
    def finished(self):
        return all(game.finished for game in self.games)

    # Returns the rank for the shift, or None while the shift is still going.
    # Every aircraft has to be cleared for Technician or Chief. Chief also needs the last one cleared by 5:00 AM.
    def rank(self):
        if not self.finished():
            return None
        if any(game.outcome != "solved" for game in self.games):
            return "Cadet"
        if max(game.finished_clock for game in self.games) <= CHIEF_BEFORE:
            return "Chief"
        return "Technician"

    # Writes the dispatcher's report for the morning: one line for each aircraft.
    def morning_report(self):
        lines = []
        for game in self.games:
            if game.outcome == "solved":
                lines.append(game.call_sign + " is cleared to depart.")
            else:
                lines.append(game.call_sign + " did not fly.")
        return {"lines": lines, "all_cleared": all(game.outcome == "solved" for game in self.games)}

    # This method returns the fleet board: one line for each aircraft, without any causes.
    def view(self):
        self.update()
        aircraft = []
        for number, game in enumerate(self.games, start=1):
            aircraft.append(
                {
                    "number": number,
                    "call_sign": game.call_sign,
                    "status": game.outcome or "open",
                    "finished_at": clock_text(game.finished_clock) if game.finished_clock is not None else None,
                    "crew_report": game.case["crew_report"],
                }
            )
        result = {
            "shift_id": self.id,
            "aircraft": aircraft,
            "cleared": sum(1 for game in self.games if game.outcome == "solved"),
            "finished": self.finished(),
            "rank": self.rank(),
            "clock": self.clock_view(),
        }
        if self.finished():
            result["morning_report"] = self.morning_report()
        return result


# Starts a new shift and remembers it. The oldest shift is forgotten if there are too many.
def start_shift(seed=None):
    shift = Shift(seed)
    SHIFTS[shift.id] = shift
    while len(SHIFTS) > MAX_SHIFTS:
        del SHIFTS[next(iter(SHIFTS))]
    return shift


# Returns every page of the manual, using the same text that "Ask the manual" searches.
def manual_pages():
    pages = {}
    for passage in ManualSearch().passages:
        page = pages.setdefault(
            passage.page_number, {"page": passage.page_number, "title": passage.title, "paragraphs": []}
        )
        page["paragraphs"].append(passage.text)
    return list(pages.values())
