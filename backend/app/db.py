# Imports the tools needed to connect to the database.
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import DATABASE_URL

# SQLite needs this extra setting so it can be used by the web server's threads.
extra_settings = {}
if DATABASE_URL.startswith("sqlite"):
    extra_settings = {"connect_args": {"check_same_thread": False}}

# The engine is the connection to the database.
engine = create_engine(DATABASE_URL, **extra_settings)

# Each request to the API creates its own session by using this.
SessionLocal = sessionmaker(bind=engine)

# All of the database tables inherit from this class.
Base = declarative_base()


# Opens a database session for one request and always closes it afterwards.
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
