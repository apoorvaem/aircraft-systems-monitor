# Loads a CSV file of sensor readings into the database.
# Run it from the backend folder with: python -m scripts.load_readings_csv sample_data/readings.csv
# Devices that do not exist yet are created. Rows with problems are skipped and listed at the end.
import sys

from app import models
from app.csv_loader import clean_rows
from app.db import SessionLocal
from app.main import save_reading, setup_database


# Loads the file, saves the good rows and prints how many rows were saved and rejected.
def main(file_path):
    setup_database()
    good_rows, rejected_rows = clean_rows(file_path)

    db = SessionLocal()
    saved = 0
    for device_name, sensor, value in good_rows:
        device = db.query(models.Device).filter(models.Device.name == device_name).first()
        if device is None:
            device = models.Device(name=device_name)
            db.add(device)
            db.commit()
            db.refresh(device)
        save_reading(db, device, sensor, value)
        saved += 1
    db.close()

    print("Saved " + str(saved) + " readings.")
    print("Skipped " + str(len(rejected_rows)) + " rows:")
    for row_number, reason in rejected_rows:
        print("  row " + str(row_number) + ": " + reason)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.load_readings_csv <file.csv>")
        sys.exit(1)
    main(sys.argv[1])
