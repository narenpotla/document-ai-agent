"""Generate a real Excel workbook for the complete filtered patient query."""
from datetime import timezone
from tempfile import SpooledTemporaryFile
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from xlsxwriter import Workbook

HOSPITAL_TZ = ZoneInfo("Asia/Kolkata")
ADDRESS_KEYS = ("full_address", "house_number", "street", "area", "city",
                "district", "state", "pin_code", "country")


def local_time(timestamp):
    # SQLite test timestamps are naive UTC. PostgreSQL supplies the offset.
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(HOSPITAL_TZ).replace(tzinfo=None)


def write_workbook(records, output):
    with Workbook(output, {"constant_memory": True, "strings_to_formulas": False,
                           "strings_to_urls": False}) as book:
        sheet = book.add_worksheet("Patients")
        sheet.freeze_panes(1, 2)
        header = book.add_format({"bg_color": "#98213B", "font_color": "white",
                                  "bold": True, "valign": "vcenter"})
        day = book.add_format({"num_format": "yyyy-mm-dd"})
        timestamp = book.add_format({"num_format": "yyyy-mm-dd hh:mm:ss"})
        headings = ["Patient number", "Full name", "Registered (IST)", "Sex", "Age",
                    "Date of birth", "Phone number", "ID number", "Full address",
                    "House number", "Street", "Area / Locality", "City", "District",
                    "State", "PIN code", "Country", "Updated (IST)", "Patient UUID"]
        widths = [19, 32, 24, 14, 9, 17, 24, 25, 54, 18, 28, 26, 22, 22, 22, 14, 20, 24, 40]
        for col, width in enumerate(widths):
            sheet.set_column(col, col, width)
        sheet.set_row(0, 26)
        sheet.write_row(0, 0, headings, header)
        row = 0
        for row, p in enumerate(records, 1):
            if row >= 1048576:
                raise HTTPException(413, "Too many patients for Excel. Narrow your filters.")
            values = [
                p.patient_number, p.name, local_time(p.created_at), p.sex, p.age,
                p.date_of_birth, p.phone_number, p.id_number,
                *(p.address.get(key) for key in ADDRESS_KEYS),
                local_time(p.updated_at), str(p.patient_uuid),
            ]
            for col, value in enumerate(values):
                fmt = timestamp if col in (2, 17) else day if col == 5 else None
                sheet.write(row, col, value, fmt)
        sheet.autofilter(0, 0, row, len(headings) - 1)


def export_patients(records):
    output = SpooledTemporaryFile(max_size=2 * 1024 * 1024)
    try:
        write_workbook(records, output)
        output.seek(0)
    except Exception:
        output.close()
        raise

    def chunks():
        with output:
            while chunk := output.read(65536):
                yield chunk

    return StreamingResponse(
        chunks(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="patients.xlsx"',
                 "Cache-Control": "no-store"},
    )
