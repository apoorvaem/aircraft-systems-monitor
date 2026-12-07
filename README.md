# Nighthawk (Flight Systems Monitor)

Nighthawk is a night-shift diagnosis game built on a simulated aircraft monitoring system. It is 2:00 AM and four aircraft have landed with faults flagged. Four flights leave at 6:00 AM. You read the sensor evidence, work out what is really wrong with each aircraft, and choose the repair before first light.

Under the game is a Python and FastAPI back end that stores sensor readings in a SQL database, raises alerts, finds root causes, answers questions from a maintenance manual and writes reports. The front end is React and TypeScript.

**All data is simulated.** This is a learning and portfolio project. It is not certified aviation software and should not be used for real maintenance.

## Quickstart

You need Python 3.11 or newer and Node 20 or newer. The whole thing takes about five minutes.

**1. Run it.** Open two terminals. In the first one, start the back end:

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app
```

In the second one, start the front end:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and press **Take Shift**. The API documentation is at http://localhost:8000/docs.

**2. Play one aircraft.** The fleet screen shows each aircraft with its loudest warning. That warning is a clue, but it is not always the real cause. Press **Investigate** on any aircraft to open its case.

**3. Use the three questions.** Every case can be solved by asking the same three things:

1. What moved first? The evidence table sorts the sensors by which one changed first.
2. What depends on it? One broken part can make other sensors look bad, so the first sensor to move is usually closer to the cause.
3. What does the manual say? Open the Manual tab to check your idea. Some wrong repairs look tempting until you read the cautions.

**4. Choose the cause and the repair.** The right answer clears the aircraft to depart and shows a debrief that explains what really happened. A wrong answer adds 30 minutes to the night clock and the fault gets worse.

## How the game works

A night has the same four aircraft every time: Heron 417, Merlin 238, Raven 906 and Osprey 351. Four problems are shuffled between them each night: a failing power unit, a worn fuel pump, a leaking fuel line and an overheating engine. Each problem leaves a different pattern in the sensors. For example, a power failure moves the electrical power first and the fuel pump pressure second, while a worn pump and a leaking fuel line each move only one sensor.

**The night clock.** The night starts at 2:00 AM and ends at first light, 6:00 AM. The clock runs while an aircraft or the manual is open. It stops when you go back to the fleet, and also after two real minutes of doing nothing. One real minute is ten minutes on the clock.

**What costs time.**

| Action | Time added |
|---|---|
| Run another ground test | 10 minutes |
| Give a wrong answer | 30 minutes |
| Hand an aircraft off to heavy maintenance | 2 hours |

The aircraft are already in the hangar, so a ground test runs the aircraft on the ground and shows how the fault changes. The chart separates the readings from the last flight from the readings taken during ground tests. Three wrong answers on one aircraft end the case, and that aircraft does not fly. Handing an aircraft off to heavy maintenance means it will not fly tonight either.

**The ending.** When the clock reaches 6:00 AM the night is over and every aircraft that is still open does not fly. The screen changes to the colors of first light, then a Night Complete screen shows a radio message that says which flights were cleared to depart. Your rank is shown on a ladder of three ranks:

| Rank | How to earn it |
|---|---|
| Chief | All four aircraft cleared by 5:00 AM |
| Technician | All four aircraft cleared before 6:00 AM |
| Cadet | Anything else |

You can review any aircraft from the ending screen, or take another shift.

**The answer stays hidden.** The cause of each problem is never sent to the browser until that case is over. The game lives in `backend/app/game.py` and does not touch the database, so playing never changes the real fleet, alerts or reports.

## Design

The screens follow Nielsen's ten usability heuristics. These are the choices that matter most:

- **Plain words.** Sensor states are written as Normal, Check Soon and Act Now instead of codes, and the evidence table shows the unit next to every number.
- **Always visible status.** The night clock, the number of wrong answers left and the time each action costs are on screen before you press anything.
- **Easy to leave and come back.** The manual keeps your open aircraft and your choices, so you can read it and return to the same place.
- **Confirmation for big choices.** Handing an aircraft off to heavy maintenance asks first, because it costs two hours.
- **Not only color.** Every status has a word as well as a color.
- **Keyboard and motion.** The screens can be used with a keyboard, and the animations are turned off for people who ask their device for less motion.

## What is under the game

- **Monitoring and alerts:** five sensors per aircraft, checked against warning and critical limits, with alerts that can be resolved.
- **Root cause finder:** follows how the systems depend on each other (low electrical power explains low fuel pump pressure) and gives each aircraft a risk score. The scoring rules are written in `backend/docs/risk_score_spec.md`.
- **Manual search:** TF-IDF search over a simulated maintenance manual. A language model can write the answer too, if an `ANTHROPIC_API_KEY` is set.
- **Live simulation:** new readings arrive every few seconds, and problems start by chance, so the dashboard changes on its own.
- **Reports:** a weekly summary, a CSV file, an Excel workbook, SQL queries and a data check.

These parts are available through the API. The game screens use only the manual and the game routes.

## Reports, SQL and Excel

```bash
cd backend
python -m scripts.run_sql_reports      # runs every query in sql/ and prints the results
python -m scripts.make_weekly_report   # writes a summary, CSV, Excel workbook and data check into reports/
```

The API also serves `GET /reports/events.xlsx`, `GET /reports/events.csv` and `GET /reports/data-check`.

- `backend/sql/` has four plain queries: events per aircraft, the sensor with the most events, open versus resolved events, and invalid readings per sensor.
- The Excel workbook has a Summary sheet where every number is a formula that counts the Events sheet, a chart, and a Data check sheet.
- `backend/reporting/format_events_report.bas` is a VBA macro that colors the events by severity. To use it, open the workbook in Excel and run it from the macro list.
- `backend/evaluation/` compares the manual search with a simpler method, and the results are in `backend/evaluation/results.md`.

## Tests

```bash
cd backend && python -m pytest -q        # back end
cd frontend && npm test                  # front end unit tests
cd frontend && npx playwright install chromium && npm run e2e   # browser tests, which start both servers
```

The same checks run on GitHub Actions for every push.

## Project layout

- `backend/app/`: the API, the game, the simulator, alerts, root cause, manual search and reports.
- `backend/app/aircraft/`: the original aircraft classes (engine, fuel, electrical and controller) from my first Aircraft Systems Monitor project, unchanged.
- `backend/manual/`: the simulated maintenance manual. The search and the game read the same files.
- `backend/sql/` and `backend/reporting/`: the SQL queries and the VBA macro.
- `frontend/src/`: the React and TypeScript app, with the fleet, the case screen, the night clock, the radio, the manual and the ending.

## Settings

- To use PostgreSQL instead of SQLite, run `docker compose up --build`.
- The keys `viewer-demo-key` and `admin-demo-key` are demo keys for the back end. Set `FSM_ADMIN_KEY` and `FSM_VIEWER_KEY` to use your own. The front end uses the admin key.
- Set `FSM_LIVE=0` to turn the live simulation off.
