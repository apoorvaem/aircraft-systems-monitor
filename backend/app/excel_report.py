# Imports openpyxl, which writes Excel files, and the data check.
import io

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font, PatternFill

from . import models
from .data_check import find_problems
from .simulator import SENSORS

# The columns of the Events sheet, in the same order as the CSV report.
EVENT_COLUMNS = ["id", "aircraft", "sensor", "severity", "value", "message", "time", "resolved"]


# Makes the first row of a sheet bold with a colored background so it is easy to see.
def style_header(sheet):
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")


# Builds the Events sheet. It is the only sheet with real data, and the Summary sheet counts from it with formulas.
def add_events_sheet(workbook, db):
    sheet = workbook.create_sheet("Events")
    sheet.append(EVENT_COLUMNS)

    names = {device.id: device.name for device in db.query(models.Device).all()}
    for event in db.query(models.Event).order_by(models.Event.id).all():
        # Excel cannot store a time zone, so the time is saved as plain text.
        sheet.append(
            [
                event.id,
                names.get(event.device_id, ""),
                event.sensor,
                event.severity,
                event.value,
                event.message,
                str(event.time),
                bool(event.resolved),
            ]
        )

    style_header(sheet)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for letter, width in zip("ABCDEFGH", [6, 14, 20, 10, 10, 50, 28, 10]):
        sheet.column_dimensions[letter].width = width


# Builds the Summary sheet. Every number is a formula that counts the Events sheet, so it updates if the data changes.
def add_summary_sheet(workbook):
    sheet = workbook.active
    sheet.title = "Summary"

    sheet["A1"] = "Flight Systems Monitor: events summary"
    sheet["A1"].font = Font(bold=True, size=14)
    sheet["A2"] = "All data is simulated. The numbers below are formulas that count the Events sheet."

    # Counts by severity and by status.
    sheet["A4"], sheet["B4"] = "Measure", "Count"
    sheet["A5"], sheet["B5"] = "Total events", "=COUNTA(Events!A2:A10000)"
    sheet["A6"], sheet["B6"] = "Critical events", '=COUNTIF(Events!D2:D10000,"critical")'
    sheet["A7"], sheet["B7"] = "Warning events", '=COUNTIF(Events!D2:D10000,"warning")'
    sheet["A8"], sheet["B8"] = "Still open", "=COUNTIF(Events!H2:H10000,FALSE)"
    sheet["A9"], sheet["B9"] = "Resolved", "=COUNTIF(Events!H2:H10000,TRUE)"
    sheet["A10"], sheet["B10"] = "Percent still open", "=IF(B5=0,0,B8/B5)"
    sheet["B10"].number_format = "0.0%"

    # Counts the events of each sensor, which is what the chart shows.
    sheet["D4"], sheet["E4"] = "Sensor", "Events"
    row = 5
    for sensor in SENSORS:
        sheet["D" + str(row)] = sensor
        sheet["E" + str(row)] = "=COUNTIF(Events!C2:C10000,D" + str(row) + ")"
        row += 1

    for cell in (sheet["A4"], sheet["B4"], sheet["D4"], sheet["E4"]):
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")
    sheet.column_dimensions["A"].width = 24
    sheet.column_dimensions["D"].width = 22

    chart = BarChart()
    chart.title = "Events by sensor"
    chart.y_axis.title = "Events"
    chart.add_data(Reference(sheet, min_col=5, min_row=4, max_row=row - 1), titles_from_data=True)
    chart.set_categories(Reference(sheet, min_col=4, min_row=5, max_row=row - 1))
    chart.legend = None
    chart.width, chart.height = 16, 8
    sheet.add_chart(chart, "A13")


# Builds the Data check sheet with one line for every problem the data check found.
def add_data_check_sheet(workbook, db):
    sheet = workbook.create_sheet("Data check")
    sheet.append(["What to look at"])
    problems = find_problems(db)
    if len(problems) == 0:
        sheet.append(["Nothing looks wrong."])
    for problem in problems:
        sheet.append([problem])
    style_header(sheet)
    sheet.column_dimensions["A"].width = 100


# Builds the whole workbook and returns it as bytes, so it can be saved to a file or sent by the API.
def build_workbook(db):
    workbook = Workbook()
    add_summary_sheet(workbook)
    add_events_sheet(workbook, db)
    add_data_check_sheet(workbook, db)

    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()
