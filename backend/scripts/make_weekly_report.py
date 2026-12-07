# Writes the weekly report, an events CSV file, an Excel workbook and a data check into a folder called reports.
# Run it from the backend folder with: python -m scripts.make_weekly_report
# To run it every Monday at 8 AM, add this line with "crontab -e":
#   0 8 * * 1  cd /path/to/backend && venv/bin/python -m scripts.make_weekly_report
import os
from datetime import date

from app.data_check import find_problems, write_problem_report
from app.db import SessionLocal
from app.excel_report import build_workbook
from app.main import setup_database
from app.reports import get_summary, write_events_csv, write_report


# Writes the four report files into the reports folder.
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

    excel_path = "reports/events_" + today + ".xlsx"
    with open(excel_path, "wb") as file:
        file.write(build_workbook(db))

    check_path = "reports/data_check_" + today + ".txt"
    with open(check_path, "w") as file:
        file.write(write_problem_report(find_problems(db)))
    db.close()

    print("Wrote " + report_path + ", " + csv_path + ", " + excel_path + " and " + check_path)


if __name__ == "__main__":
    main()
