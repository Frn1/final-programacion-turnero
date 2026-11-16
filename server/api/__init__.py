import os
from datetime import date

import gspread
from flask import Blueprint, abort, current_app
from gspread.spreadsheet import Spreadsheet
from gspread.utils import DateTimeOption, ValueRenderOption
from gspread.worksheet import Worksheet

from server.extensions import (
    DATES_ROW,
    SCHEDULE_TIME_SLOT_COUNT,
    cache,
    is_time_slot_open,
    lotus_serial_to_date,
    schedule_index_to_time_slot,
    time_slot_to_str,
    time_slots,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")

__SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
__sheets_client = gspread.service_account(filename="read_credentials.json", scopes=__SCOPES)
_schedule_spreadsheet: Spreadsheet | None = None
_schedule_worksheet: Worksheet | None = None


def get_worksheet() -> Worksheet:
    global _schedule_spreadsheet, _schedule_worksheet
    if not _schedule_worksheet:
        if not _schedule_spreadsheet:
            spreadsheet_id: str | None = current_app.config.get("SCHEDULE_SPREADSHEET_ID")
            if not spreadsheet_id:
                raise ValueError("Missing config parameter: SCHEDULE_SPREADSHEET_ID")
            _schedule_spreadsheet = __sheets_client.open_by_key(
                spreadsheet_id
            )
        worksheet_name: str | None = current_app.config.get("SCHEDULE_WORKSHEET_NAME")
        if not worksheet_name:
            raise ValueError("Missing config parameter: SCHEDULE_WORKSHEET_NAME")
        _schedule_worksheet = _schedule_spreadsheet.worksheet(worksheet_name)

    return _schedule_worksheet


@cache.cached(key_prefix="InternalDates")
def get_available_dates_internal() -> dict[date, int]:
    worksheet = get_worksheet()
    available_dates: list = worksheet.row_values(
        DATES_ROW,
        value_render_option=ValueRenderOption.unformatted,
        date_time_render_option=DateTimeOption.serial_number,
    )
    available_dates_with_column = {
        lotus_serial_to_date(available_dates[i]): i
        + 1  # Columns are 1-indexed, not 0-indexed
        for i in range(len(available_dates))
        if available_dates[i]
    }
    return available_dates_with_column


@api_bp.get("/dates")
def get_available_dates() -> list[str]:
    return [k.isoformat() for k in get_available_dates_internal()]


def get_slots_internal(date_str: str) -> list[str]:
    """Gets the slots for a date.
    Raises ValueError if the date is invalid, or IndexError if it does not exist."""
    worksheet = get_worksheet()

    date_requested = date.fromisoformat(date_str)
    available_dates = get_available_dates_internal()
    date_col = available_dates.get(date_requested)
    if not date_col:
        raise IndexError("Date not found")

    return [str(v) for v in worksheet.col_values(date_col)[1:]]


@api_bp.get("/schedule/<path:date_str>")
@cache.memoize()
def get_schedule(date_str: str) -> dict[str, bool]:
    try:
        slots = get_slots_internal(date_str)
    except ValueError:
        abort(403, "Invalid date string.")
    except IndexError:
        abort(404, "Date not found.")
    availability: list[str] = [str(v or "").strip() for v in slots]
    available_times = [
        time_slot_to_str(t)
        for t in time_slots()
    ]
    assert availability is not list[str]
    output: dict[str, bool] = {
        available_times[i]: is_time_slot_open(value)
        for i, value in enumerate(availability)
        if i < len(available_times)
    }
    return output
