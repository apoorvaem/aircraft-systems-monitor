# Imports the tools used by the tests.
import os
import tempfile

# Creates a temporary database file so the tests never touch a real database.
# This must be set before the app is imported.
temp_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DATABASE_URL"] = "sqlite:///" + temp_file.name

# The live simulation and the demo aircraft are off, so every test starts with an empty database and nothing changes by itself.
os.environ["FSM_LIVE"] = "0"
os.environ["FSM_SEED"] = "0"

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine
from app.main import app, setup_database

# The API keys that are used in the tests.
ADMIN = {"X-API-Key": "admin-demo-key"}
VIEWER = {"X-API-Key": "viewer-demo-key"}


# Gives each test a new, empty database and a client to send requests with.
@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    setup_database()
    with TestClient(app) as test_client:
        yield test_client
