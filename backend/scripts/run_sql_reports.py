# Runs every query in the sql folder and prints the result as a table.
# Run it from the backend folder with: python -m scripts.run_sql_reports
import os

from sqlalchemy import text

from app.db import SessionLocal
from app.main import setup_database

SQL_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sql")


# Runs one query and returns the column names and the rows.
def run_query(db, query):
    result = db.execute(text(query))
    return list(result.keys()), [list(row) for row in result.fetchall()]


# Turns the columns and rows into text with the columns lined up.
def format_table(columns, rows):
    if len(rows) == 0:
        return "(no rows)"

    widths = [len(column) for column in columns]
    for row in rows:
        for number, value in enumerate(row):
            widths[number] = max(widths[number], len(str(value)))

    lines = ["  ".join(column.ljust(widths[number]) for number, column in enumerate(columns))]
    for row in rows:
        lines.append("  ".join(str(value).ljust(widths[number]) for number, value in enumerate(row)))
    return "\n".join(lines)


# Runs every SQL file in the sql folder and prints the results.
def main():
    setup_database()
    db = SessionLocal()

    for file_name in sorted(os.listdir(SQL_FOLDER)):
        if not file_name.endswith(".sql"):
            continue
        with open(os.path.join(SQL_FOLDER, file_name)) as file:
            query = file.read()

        print("== " + file_name)
        columns, rows = run_query(db, query)
        print(format_table(columns, rows))
        print()
    db.close()


if __name__ == "__main__":
    main()
