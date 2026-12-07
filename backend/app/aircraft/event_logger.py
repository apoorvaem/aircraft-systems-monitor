# Imports datetime module in order to record the time of each event.
from datetime import datetime


# The EventLogger class stores a history of events that occur during the simulation.
class EventLogger:

    # Creates empty list to store the event messages.
    def __init__(self):
        self.events = []

    # Records a new event in log.
    def log_event(self, message):

        # Records the current time.
        curr_time = datetime.now().strftime("%H:%M:%S")

        # Combines the time and the message together.
        event = f"{curr_time} - {message}"

        # Appends event into the log.
        self.events.append(event)
