# Imports csv to read the file and the simulator's sensor list to check each row.
import csv
import math

from .simulator import SENSORS


# Reads a CSV file of sensor readings and splits the rows into good rows and rejected rows.
# The columns are device, sensor and value.
# A row is rejected if a field is empty, the sensor is unknown, the value is not a number, or the row is a duplicate.
# A reading outside of the sensor's range is not rejected here. It is kept and flagged as invalid when it is saved.
def clean_rows(file_path):
    good_rows = []
    rejected_rows = []
    seen = set()

    with open(file_path, newline="") as file:
        reader = csv.DictReader(file)
        for row_number, row in enumerate(reader, start=2):
            device = (row.get("device") or "").strip()
            sensor = (row.get("sensor") or "").strip()
            value_text = (row.get("value") or "").strip()

            if device == "" or sensor == "" or value_text == "":
                rejected_rows.append((row_number, "empty field"))
                continue

            if sensor not in SENSORS:
                rejected_rows.append((row_number, "unknown sensor " + sensor))
                continue

            try:
                value = float(value_text)
            except ValueError:
                rejected_rows.append((row_number, "value is not a number: " + value_text))
                continue

            if not math.isfinite(value):
                rejected_rows.append((row_number, "value is not a real number"))
                continue

            # A row that is exactly the same as an earlier row is a duplicate.
            key = (device, sensor, value, row.get("note"))
            if key in seen:
                rejected_rows.append((row_number, "duplicate row"))
                continue
            seen.add(key)

            good_rows.append((device, sensor, value))

    return good_rows, rejected_rows
