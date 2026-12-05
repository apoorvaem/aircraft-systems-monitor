# Writes the weekly report and an events CSV file into a folder called reports.
# Run it from the backend folder with: python -m scripts.make_weekly_report
# To run it every Monday at 8 AM, add this line with "crontab -e":
#   0 8 * * 1  cd /path/to/backend && venv/bin/python -m scripts.make_weekly_report
import os
from datetime import date

from app.db import SessionLocal
from app.main import setup_database
from app.reports import get_summary, write_events_csv, write_report


def main():
    setup_database()
    os.makedirs("reports", exist_ok=True)

    db = SessionLocal()
    today = str(date.today())

    report_path = "reports/weekly_report_" + today + ".md"
    with open(report_path, "w") as file:
        file.write(write_report(get_summary(db)))

    csv_path = "reports/events_" + today + ".csv"
    with open(csv_path, "w") as file:
        file.write(write_events_csv(db))
    db.close()

    print("Wrote " + report_path + " and " + csv_path)


if __name__ == "__main__":
    main()
