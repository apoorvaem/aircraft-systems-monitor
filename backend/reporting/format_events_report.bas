Attribute VB_Name = "FormatEventsReport"
' This macro formats the Events sheet of the workbook from the API (/reports/events.xlsx).
' It colors every critical row red and every warning row yellow, then shows the Summary sheet.
' To use it: open the workbook, press Alt+F11, choose File > Import File, pick this file, and run FormatEventsReport.
' Save the workbook as .xlsm if you want to keep the macro inside it.

Sub FormatEventsReport()
    Dim events As Worksheet
    Dim lastRow As Long
    Dim row As Long

    Set events = ThisWorkbook.Worksheets("Events")
    lastRow = events.Cells(events.Rows.Count, 1).End(xlUp).row

    ' Removes old colors first so running the macro twice does not leave wrong colors.
    events.Range("A2:H" & lastRow).Interior.ColorIndex = xlNone

    ' Checks the severity column (D) of each event and colors the whole row.
    For row = 2 To lastRow
        If events.Cells(row, 4).Value = "critical" Then
            events.Range("A" & row & ":H" & row).Interior.Color = RGB(255, 199, 206)
        ElseIf events.Cells(row, 4).Value = "warning" Then
            events.Range("A" & row & ":H" & row).Interior.Color = RGB(255, 235, 156)
        End If
    Next row

    ' Recalculates the formulas on the Summary sheet and shows it.
    ThisWorkbook.Application.Calculate
    ThisWorkbook.Worksheets("Summary").Activate
    MsgBox "Events report formatted. " & (lastRow - 1) & " events checked."
End Sub
