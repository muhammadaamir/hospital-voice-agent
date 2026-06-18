import os
from datetime import datetime
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, Alignment, PatternFill
from database.mongodb import MongoDB


EXPORT_PATH = os.environ.get("EXCEL_EXPORT_PATH", "data/appointments.xlsx")

HEADERS = [
    "Ref No", "Patient Name", "Phone", "Symptoms",
    "Doctor", "Day", "Time", "Status", "Created At"
]


def _apply_header_style(ws):
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")


async def export_appointments_to_excel(filepath: str = EXPORT_PATH) -> str:
    db = MongoDB()
    appointments = await db.find_appointments({})

    wb = Workbook()
    ws = wb.active
    ws.title = "Appointments"

    ws.append(HEADERS)
    _apply_header_style(ws)

    for appt in appointments:
        ws.append([
            appt.get("ref_no", ""),
            appt.get("patient_name", ""),
            appt.get("patient_phone", ""),
            appt.get("symptoms", ""),
            appt.get("doctor_name", ""),
            appt.get("day", ""),
            appt.get("time", ""),
            appt.get("status", "confirmed"),
            appt.get("created_at", ""),
        ])

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

    wb.save(filepath)
    return filepath


def read_appointments_from_excel(filepath: str = EXPORT_PATH) -> list[dict]:
    if not os.path.exists(filepath):
        return []

    wb = load_workbook(filepath)
    ws = wb.active
    headers = [cell.value for cell in ws[1]]

    appointments = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if any(row):
            appointments.append(dict(zip(headers, row)))
    return appointments
