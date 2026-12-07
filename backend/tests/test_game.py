# Tests for the Nighthawk game: the cases, the evidence, the night clock and the morning report.
import pytest

from app import game as game_module
from app.game import CASES, CAUSES, DAWN, FIXES, FLEET, START_CLOCK, Game, Shift, clock_text, start_shift
from .conftest import VIEWER


# Replaces the real time with a clock that only moves when the test says so.
class FakeTime:

    def __init__(self):
        self.now = 1000.0

    def pass_seconds(self, seconds):
        self.now += seconds


@pytest.fixture
def fake_time(monkeypatch):
    fake = FakeTime()
    monkeypatch.setattr(game_module, "real_seconds", lambda: fake.now)
    return fake


# The aircraft should already be in trouble when the case starts, with several steps of readings to look at.
def test_a_new_case_starts_with_readings():
    case = Game("pump_wear", seed=1)
    assert len(case.history) == 6
    assert not case.finished
    assert case.view()["crew_report"] != ""


# The same number should make the same shift, so a result can be repeated.
def test_same_seed_gives_same_shift():
    first = Shift(seed=5)
    second = Shift(seed=5)
    assert [game.case_id for game in first.games] == [game.case_id for game in second.games]
    assert first.games[0].history == second.games[0].history


# The fleet is always the same four aircraft, and each one has a different problem picked from the six that exist.
def test_the_fleet_is_fixed():
    assert FLEET == ["Heron 417", "Merlin 238", "Raven 906", "Osprey 351"]
    for seed in range(5):
        shift = Shift(seed=seed)
        assert [game.call_sign for game in shift.games] == FLEET
        case_ids = [game.case_id for game in shift.games]
        assert len(set(case_ids)) == 4 and set(case_ids) <= set(CASES)


# Each problem should be clearly different in the evidence. The sensor that moved first should be the expected one.
def test_the_evidence_points_to_the_right_sensor():
    expected = {
        "power_failure": "bus_voltage_v",
        "pump_wear": "fuel_pressure_psi",
        "fuel_leak": "fuel_level_pct",
        "engine_heat": "engine_temp_c",
        "sensor_fault": "bus_voltage_v",
        "clogged_filter": "fuel_pressure_psi",
    }
    for case_id, sensor in expected.items():
        for seed in range(10):
            rows = Game(case_id, seed=seed).evidence()
            assert rows[0]["order"] == 1, (case_id, seed)
            assert rows[0]["sensor"] in (sensor, "engine_rpm"), (case_id, seed)


# The pump and the leak both look like a fuel problem, but only one sensor moves in each, and the other stays steady.
def test_pump_wear_and_fuel_leak_can_be_told_apart():
    for seed in range(10):
        pump = {row["sensor"]: row for row in Game("pump_wear", seed=seed).evidence()}
        leak = {row["sensor"]: row for row in Game("fuel_leak", seed=seed).evidence()}
        assert pump["fuel_pressure_psi"]["order"] == 1 and pump["fuel_level_pct"]["order"] is None
        assert leak["fuel_level_pct"]["order"] == 1 and leak["fuel_pressure_psi"]["order"] is None


# In the power failure the electrical power moves first and the fuel pump pressure moves after it.
def test_power_failure_moves_the_voltage_before_the_pump():
    for seed in range(10):
        rows = {row["sensor"]: row for row in Game("power_failure", seed=seed).evidence()}
        assert rows["bus_voltage_v"]["order"] == 1
        assert rows["fuel_pressure_psi"]["order"] == 2
        assert rows["fuel_pressure_psi"]["now"] == 0
        assert rows["engine_temp_c"]["order"] is None


# A false voltage reading looks like a power failure, but the fuel pump keeps its pressure. That is the clue that the sensor is lying.
def test_a_faulty_sensor_does_not_stop_the_pump():
    for seed in range(10):
        rows = {row["sensor"]: row for row in Game("sensor_fault", seed=seed).evidence()}
        assert rows["bus_voltage_v"]["order"] == 1
        assert rows["bus_voltage_v"]["state"] == "critical"
        assert rows["fuel_pressure_psi"]["order"] is None
        assert rows["fuel_pressure_psi"]["now"] > 70


# A clogged filter lowers the pressure first and the engine speed second. A worn pump never touches the engine speed.
def test_a_clogged_filter_also_lowers_the_engine_speed():
    for seed in range(10):
        rows = {row["sensor"]: row for row in Game("clogged_filter", seed=seed).evidence()}
        assert rows["fuel_pressure_psi"]["order"] == 1
        assert rows["engine_rpm"]["order"] == 2
        assert rows["engine_rpm"]["change"] < 0
        pump = {row["sensor"]: row for row in Game("pump_wear", seed=seed).evidence()}
        assert pump["engine_rpm"]["order"] is None


# In the engine problem the temperature and the speed rise together, so they share the first place.
def test_engine_heat_moves_two_sensors_together():
    rows = {row["sensor"]: row for row in Game("engine_heat", seed=3).evidence()}
    assert rows["engine_temp_c"]["order"] == rows["engine_rpm"]["order"] == 1
    assert rows["fuel_level_pct"]["order"] is None


# Sensors that never moved come last in the table.
def test_steady_sensors_come_last():
    orders = [row["order"] for row in Game("pump_wear", seed=1).evidence()]
    assert orders[0] == 1
    assert orders[1:] == [None, None, None, None]


# The player should never be sent the cause while the case is running. The crew report only describes symptoms.
def test_the_view_does_not_reveal_the_cause():
    case = Game("power_failure", seed=4)
    text = str(case.view())
    assert "power_failure" not in text
    assert "debrief" not in case.view()
    assert CASES["power_failure"]["story"] not in text
    for details in CASES.values():
        for cause_label in CAUSES.values():
            assert cause_label.lower() not in details["crew_report"].lower()


# Every aircraft is offered exactly three fixes: the right one and two wrong ones.
def test_three_fixes_are_offered():
    for case_id, details in CASES.items():
        offered = [item["id"] for item in Game(case_id, seed=1).view()["fixes"]]
        assert len(offered) == 3 and details["fix"] in offered
        assert set(offered) <= set(FIXES)


# Waiting adds ten minutes, and the problem keeps getting worse for those ten minutes.
def test_waiting_adds_ten_minutes():
    case = Game("fuel_leak", seed=1)
    before = case.history[-1]["readings"]["fuel_level_pct"]
    case.wait()
    assert case.penalty_minutes == 10
    assert case.last_penalty == {"minutes": 10, "reason": "You ran another test"}
    assert len(case.history) == 7
    assert case.history[-1]["readings"]["fuel_level_pct"] < before


# The right answer recovers the aircraft, and the readings come back to normal.
def test_the_right_answer_solves_every_case():
    for case_id, details in CASES.items():
        case = Game(case_id, seed=1)
        result = case.answer(details["cause"], details["fix"])
        assert result == {"cause_right": True, "fix_right": True}
        assert case.finished and case.outcome == "solved"
        assert case.penalty_minutes == 0
        for row in case.evidence():
            assert abs(row["now"] - row["normal"]) < 0.2


# A wrong answer adds thirty minutes, makes the problem worse for thirty minutes, and says which part was wrong.
def test_a_wrong_answer_adds_thirty_minutes():
    case = Game("power_failure", seed=1)
    result = case.answer("fuel_pump", "reset_power")
    assert result == {"cause_right": False, "fix_right": True}
    assert case.penalty_minutes == 30
    assert len(case.history) == 9
    assert not case.finished


# Three wrong answers end the case, and the aircraft could not be cleared.
def test_three_wrong_answers_end_the_case():
    case = Game("fuel_leak", seed=1)
    for number in range(3):
        case.answer("power_unit", "top_up")
    assert case.finished and case.outcome == "failed"
    assert case.penalty_minutes == 90


# Grounding is safe and adds two hours to the clock. The problem is not fixed.
def test_grounding_adds_two_hours():
    case = Game("engine_heat", seed=1)
    case.answer("", "ground")
    assert case.outcome == "grounded"
    assert case.penalty_minutes == 120


# The debrief explains what happened, answers the three questions and uses the manual text.
def test_the_debrief_uses_the_manual():
    case = Game("power_failure", seed=1)
    case.answer("power_unit", "reset_power")
    debrief = case.view()["debrief"]
    assert debrief["right_cause"] == "The power unit is failing"
    assert [item["question"] for item in debrief["three_questions"]] == [
        "What Moved First?",
        "What Depends on It?",
        "What Does the Manual Say?",
    ]
    assert "restore electrical power first" in debrief["three_questions"][2]["answer"]


# Every problem has a manual page, and its text is used in the debrief.
def test_every_problem_has_a_manual_page():
    for case_id, details in CASES.items():
        case = Game(case_id, seed=1)
        case.answer(details["cause"], details["fix"])
        text = case.view()["debrief"]["three_questions"][2]["answer"]
        assert text != "" and not text.startswith("SIMULATED"), case_id


# The clock text should look like a clock.
def test_clock_text():
    assert clock_text(START_CLOCK) == "2:00 AM"
    assert clock_text(DAWN) == "6:00 AM"
    assert clock_text(1440 + 5) == "12:05 AM"


# The night clock starts at 2:00 AM and does not move while no case is open.
def test_the_clock_starts_at_0247(fake_time):
    shift = Shift(seed=1)
    fake_time.pass_seconds(500)
    assert shift.clock_view()["text"] == "2:00 AM"
    assert shift.clock_view()["running"] is False


# While a case is open, one real minute is ten minutes on the night clock.
def test_the_clock_runs_while_a_case_is_open(fake_time):
    shift = Shift(seed=1)
    shift.games[0].open()
    fake_time.pass_seconds(60)
    assert shift.clock_view()["running"] is True
    assert shift.clock_view()["minutes"] == START_CLOCK + 10

    # Leaving the case stops the clock, and the time spent stays on it.
    shift.games[0].leave()
    fake_time.pass_seconds(600)
    assert shift.clock_view()["minutes"] == START_CLOCK + 10
    assert shift.clock_view()["running"] is False


# A long pause is only counted up to two real minutes, so leaving the page open does not burn the whole night.
def test_long_pauses_are_capped(fake_time):
    shift = Shift(seed=1)
    shift.games[0].open()
    fake_time.pass_seconds(5000)
    assert shift.clock_view()["minutes"] == START_CLOCK + 20


# Penalties from every aircraft add up on the same clock.
def test_penalties_add_to_the_shared_clock(fake_time):
    shift = Shift(seed=1)
    shift.games[0].wait()
    shift.games[1].answer("", "ground")
    assert shift.clock_view()["minutes"] == START_CLOCK + 10 + 120


# The time log lists the time spent investigating and every penalty, with the reason.
def test_the_time_log(fake_time):
    case = Shift(seed=1).games[0]
    case.open()
    fake_time.pass_seconds(60)
    case.wait()
    case.answer("", "ground")
    log = case.view()["time_log"]
    assert log[0] == {"minutes": 10, "reason": "Time spent investigating"}
    assert {"minutes": 10, "reason": "You ran another test"} in log
    assert {"minutes": 120, "reason": "You handed the aircraft to heavy maintenance"} in log


# Solving all four by 5:00 AM gives Chief and a good morning report.
def test_a_fast_shift_is_a_chief(fake_time):
    shift = Shift(seed=2)
    assert shift.rank() is None
    for game in shift.games:
        game.open()
        fake_time.pass_seconds(30)
        game.answer(game.case["cause"], game.case["fix"])
    assert shift.rank() == "Chief"
    report = shift.view()["morning_report"]
    assert report["all_cleared"] is True
    assert report["lines"][0] == "Heron 417 is cleared to depart."


# Finishing after 5:00 AM but before dawn gives Technician.
def test_a_slower_shift_is_a_technician(fake_time):
    shift = Shift(seed=2)
    for game in shift.games:
        game.open()
        fake_time.pass_seconds(30)
        for number in range(5):
            game.wait()
        game.answer(game.case["cause"], game.case["fix"])
    assert shift.rank() == "Technician"
    assert shift.view()["morning_report"]["all_cleared"] is True


# Fixing an aircraft after first light is too late: it does not fly, and the shift is a Cadet.
def test_a_late_aircraft(fake_time):
    shift = Shift(seed=2)
    for game in shift.games[:3]:
        game.answer(game.case["cause"], game.case["fix"])
    for number in range(30):
        shift.games[3].wait()
    shift.games[3].answer(shift.games[3].case["cause"], shift.games[3].case["fix"])
    assert shift.games[3].outcome == "out_of_time"
    assert shift.rank() == "Cadet"
    report = shift.view()["morning_report"]
    assert report["lines"][3] == "Osprey 351 did not fly."
    assert report["all_cleared"] is False


# When the clock reaches first light the night is over: every open aircraft does not fly and the clock stops at 6:00 AM.
def test_the_night_ends_at_first_light(fake_time):
    shift = Shift(seed=2)
    shift.games[0].answer(shift.games[0].case["cause"], shift.games[0].case["fix"])
    shift.games[1].open()
    fake_time.pass_seconds(100)
    for number in range(25):
        shift.games[1].wait()
    view = shift.view()
    assert view["finished"] is True
    assert [line["status"] for line in view["aircraft"]] == ["solved", "out_of_time", "out_of_time", "out_of_time"]
    assert view["clock"]["text"] == "6:00 AM"
    assert view["rank"] == "Cadet"
    assert shift.games[1].view()["debrief"]["right_repair"]
    assert shift.games[1].active_since is None


# Grounding an aircraft means it does not fly, so the shift cannot be better than Cadet.
def test_a_grounded_aircraft_means_cadet(fake_time):
    shift = Shift(seed=2)
    for game in shift.games[:3]:
        game.answer(game.case["cause"], game.case["fix"])
    shift.games[3].answer("", "ground")
    assert shift.rank() == "Cadet"
    assert shift.view()["morning_report"]["lines"][3] == "Osprey 351 did not fly."


# An aircraft that could not be repaired makes the shift a Cadet, even when it was fast.
def test_a_failed_aircraft_means_cadet(fake_time):
    shift = Shift(seed=2)
    for game in shift.games[:3]:
        game.answer(game.case["cause"], game.case["fix"])
    for number in range(3):
        shift.games[3].answer("power_unit", "top_up")
    assert shift.rank() == "Cadet"
    assert shift.view()["morning_report"]["lines"][3] == "Osprey 351 did not fly."


# The fleet board shows the aircraft and the loudest sensor of each one, but never a cause.
def test_the_fleet_board_hides_the_causes():
    board = Shift(seed=1).view()
    assert [line["call_sign"] for line in board["aircraft"]] == FLEET
    assert board["aircraft"][0]["status"] == "open"
    assert board["cleared"] == 0
    assert board["clock"]["text"] == "2:00 AM"
    for name in CASES:
        assert name not in str(board)


# A full shift through the API.
def test_playing_through_the_api(client):
    board = client.post("/game/start", params={"seed": 7}, headers=VIEWER).json()
    shift = game_module.SHIFTS[board["shift_id"]]
    prefix = "/game/" + board["shift_id"]
    assert len(board["aircraft"]) == 4

    first = client.get(prefix + "/1", headers=VIEWER).json()
    assert len(first["fixes"]) == 3 and len(first["causes"]) == 6
    assert first["clock"]["running"] is True

    waited = client.post(prefix + "/1/wait", headers=VIEWER).json()
    assert waited["penalty"] == {"minutes": 10, "reason": "You ran another test"}

    wrong = client.post(prefix + "/1/answer", json={"cause": "x", "fix": shift.games[0].fix_ids[0]}, headers=VIEWER)
    assert wrong.status_code == 400

    for number, game in enumerate(shift.games, start=1):
        answer = client.post(
            prefix + "/" + str(number) + "/answer",
            json={"cause": game.case["cause"], "fix": game.case["fix"]},
            headers=VIEWER,
        ).json()
        assert answer["outcome"] == "solved" and "debrief" in answer and answer["penalty"] is None

    final = client.get(prefix, headers=VIEWER).json()
    assert final["finished"] and final["rank"] == "Chief" and final["cleared"] == 4
    assert "morning_report" in final


# Mistakes in the requests should get clear errors.
def test_game_errors(client):
    assert client.get("/game/nothing", headers=VIEWER).status_code == 404
    shift_id = client.post("/game/start", headers=VIEWER).json()["shift_id"]
    assert client.get("/game/" + shift_id + "/9", headers=VIEWER).status_code == 404
    client.post("/game/" + shift_id + "/1/answer", json={"cause": "", "fix": "ground"}, headers=VIEWER)
    assert client.post("/game/" + shift_id + "/1/wait", headers=VIEWER).status_code == 409
    assert client.post("/game/start").status_code in (401, 403)


# Going back to the fleet stops the clock.
def test_leaving_stops_the_clock(client):
    board = client.post("/game/start", headers=VIEWER).json()
    prefix = "/game/" + board["shift_id"]
    assert client.get(prefix + "/2", headers=VIEWER).json()["clock"]["running"] is True
    assert client.post(prefix + "/2/leave", headers=VIEWER).json()["running"] is False


# The manual pages should include the two pages written for the new problems.
def test_manual_pages(client):
    pages = client.get("/game/manual", headers=VIEWER).json()
    assert len(pages) == 8
    assert pages[2]["title"] == "Electrical Power Failure"
    assert pages[6]["title"] == "Clogged Fuel Filter"
    assert pages[7]["title"] == "Voltage Sensor Check"


# Playing must not change the real fleet, its events or its readings.
def test_a_game_does_not_touch_the_fleet(client):
    shift_id = client.post("/game/start", headers=VIEWER).json()["shift_id"]
    client.post("/game/" + shift_id + "/1/wait", headers=VIEWER)
    assert client.get("/events", headers=VIEWER).json() == []
    assert client.get("/devices", headers=VIEWER).json() == []


# Only the newest shifts are kept in memory.
def test_old_shifts_are_forgotten():
    first = start_shift(seed=1)
    for number in range(game_module.MAX_SHIFTS + 1):
        start_shift(seed=number)
    assert first.id not in game_module.SHIFTS
    assert len(game_module.SHIFTS) == game_module.MAX_SHIFTS


# The first readings are the recording of the last flight. Each test run after that adds readings, and the chart is told where the flight ends.
def test_the_chart_knows_where_the_flight_data_ends(fake_time):
    game = Shift(seed=1).games[0]
    assert game.view()["flight_steps"] == 6 and game.view()["steps"] == 6
    game.wait()
    assert game.view()["flight_steps"] == 6 and game.view()["steps"] == 7
