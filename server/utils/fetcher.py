from dotenv import load_dotenv
load_dotenv()

import os
import datetime
from pathlib import Path
import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

_sheet_key = os.getenv("GOOGLE_SHEET_KEY")
if not _sheet_key:
    raise RuntimeError("GOOGLE_SHEET_KEY environment variable is not set")

_credentials_path = Path(__file__).parent.parent / "google_sheet_credentials.json"
creds = Credentials.from_service_account_file(str(_credentials_path), scopes=SCOPES)
client = gspread.authorize(creds)
spreadsheet = client.open_by_key(_sheet_key)


def _to_iso(date_str: str) -> str:
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.datetime.strptime(str(date_str).strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return str(date_str).strip()


def _to_hhmm(time_str: str) -> str:
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M:%S %p", "%I %p"):
        try:
            return datetime.datetime.strptime(str(time_str).strip().upper(), fmt).strftime("%H:%M")
        except ValueError:
            continue
    return str(time_str).strip()


def _normalise_row(row: dict) -> dict:
    return {**row, "date": _to_iso(row["date"]), "time": _to_hhmm(row["time"])}


def check_availability(date: str) -> list[dict]:
    sheet = spreadsheet.worksheet("availability")
    rows = [_normalise_row(r) for r in sheet.get_all_records()]
    return [r for r in rows if r["date"] == date]


def get_nearby_availability(from_date: str, limit: int = 3) -> list[dict]:
    sheet = spreadsheet.worksheet("availability")
    slots_by_date: dict[str, list[str]] = {}
    for row in [_normalise_row(r) for r in sheet.get_all_records()]:
        if row["date"] >= from_date and row["available_seats"] > 0:
            slots_by_date.setdefault(row["date"], []).append(row["time"])
    return [
        {"date": date, "times": times}
        for date, times in sorted(slots_by_date.items())[:limit]
    ]


def record_booking(customer_name: str, date: str, time: str, seats: int, notes: str | None = None) -> None:

    # Step 1: Record booking
    booking_sheet = spreadsheet.worksheet("bookings")
    new_booking = [customer_name, date, time, seats, notes if notes else '', datetime.datetime.now().isoformat()]
    booking_sheet.append_row(new_booking)

    # Step 2: Update availability
    availability_sheet = spreadsheet.worksheet("availability")
    availability_list = availability_sheet.get_all_records()
    for i, row in enumerate(availability_list):
        if _to_iso(row["date"]) == date and _to_hhmm(row["time"]) == time:
            sheet_row = i + 2  # +1 for 0-index, +1 for header
            new_booked = row['booked_seats'] + seats
            new_available = row['available_seats'] - seats
            availability_sheet.update([[new_booked, new_available]], f"D{sheet_row}:E{sheet_row}")
            break

    return None


def track_interaction(customer_name: str, date: str, time: str, is_booking: bool, notes: str | None = None) -> None:
    mgt_sheet = spreadsheet.worksheet('management')
    new_record = [datetime.datetime.now().isoformat(), customer_name, date, time, is_booking, notes if notes else '']
    mgt_sheet.append_row(new_record)
    return None
