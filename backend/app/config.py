# Imports os so the settings can be read from environment variables.
import os

# The address of the database. If nothing is set, a local SQLite file is used so the project runs without any setup.
# docker-compose.yml sets this to PostgreSQL instead.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fsm.db")

# Each API key is linked to a role. A viewer can only read data and an admin can also change data.
# These are demo keys for the project. Set FSM_ADMIN_KEY and FSM_VIEWER_KEY to use different ones.
API_KEYS = {
    os.getenv("FSM_VIEWER_KEY", "viewer-demo-key"): "viewer",
    os.getenv("FSM_ADMIN_KEY", "admin-demo-key"): "admin",
}

# The web addresses that are allowed to use the API from a browser. The React app runs on one of these while it is developed.
# Set FSM_CORS_ORIGINS to a comma separated list to allow other addresses.
CORS_ORIGINS = os.getenv("FSM_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")

# When this is on, the back end creates new readings for every aircraft by itself, so the dashboard is alive without anyone pressing a button.
# Set FSM_LIVE=0 to turn it off. The tests turn it off so their results are always the same.
LIVE_SIMULATION = os.getenv("FSM_LIVE", "1") == "1"

# How many seconds pass between two new readings.
LIVE_SECONDS = float(os.getenv("FSM_LIVE_SECONDS", "3"))

# When this is on and the database has no aircraft yet, a small demo fleet is added the first time the back end starts.
SEED_DEMO_FLEET = os.getenv("FSM_SEED", "1") == "1"

# How many readings are kept for each aircraft. Older ones are deleted so the database does not grow forever.
KEEP_READINGS = int(os.getenv("FSM_KEEP_READINGS", "3000"))

# When someone starts a situation by hand, the live simulation leaves that aircraft alone for this many seconds, so the situation can be seen.
# After that the aircraft goes back to normal by itself and its alerts are closed.
HOLD_SECONDS = float(os.getenv("FSM_HOLD_SECONDS", "60"))
