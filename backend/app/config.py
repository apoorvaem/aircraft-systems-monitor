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
