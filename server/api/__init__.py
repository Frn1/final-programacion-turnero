from datetime import date

import gspread
from flask import Blueprint, current_app
from gspread.spreadsheet import Spreadsheet
from gspread.utils import DateTimeOption, ValueRenderOption
from gspread.worksheet import Worksheet

from server.extensions import (
    DATES_ROW,
    cache,
    dates_to_str,
    lotus_serial_to_date,
)

__SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
__sheets_client = gspread.service_account(
    filename="read_credentials.json", scopes=__SCOPES
)
__schedule_spreadsheet: Spreadsheet | None = None
__schedule_worksheet: Worksheet | None = None


def __ensure_worksheet() -> Worksheet:
    """Gets the schedule worksheet if we dont have it stored"""
    global __schedule_spreadsheet, __schedule_worksheet
    if not __schedule_worksheet or not __schedule_spreadsheet:
        (__schedule_spreadsheet, __schedule_worksheet) = get_worksheet(__sheets_client)

    return __schedule_worksheet


def get_worksheet(
    client: gspread.Client,
    spreadsheet_id: str | None = None,
    worksheet_name: str | None = None,
) -> tuple[Spreadsheet, Worksheet]:
    """Gets the schedule worksheet"""
    spreadsheet_id = spreadsheet_id or current_app.config.get("SCHEDULE_SPREADSHEET_ID")
    if not spreadsheet_id:
        raise ValueError("Missing config parameter: SCHEDULE_SPREADSHEET_ID")
    schedule_spreadsheet = client.open_by_key(spreadsheet_id)
    worksheet_name = current_app.config.get("SCHEDULE_WORKSHEET_NAME")
    if not worksheet_name:
        raise ValueError("Missing config parameter: SCHEDULE_WORKSHEET_NAME")
    schedule_worksheet = schedule_spreadsheet.worksheet(worksheet_name)
    return (schedule_spreadsheet, schedule_worksheet)


def get_available_dates_and_indexes_uncached() -> dict[date, int]:
    """Returns a dictionary of available dates and their column indexes.

    This call is EXPENSIVE, only use it when necessary."""
    worksheet = __ensure_worksheet()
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


def get_available_dates_uncached() -> list[str]:
    """Gets a list of all available dates. This operation is EXPENSIVE, so use it with caution."""
    return list(dates_to_str(get_available_dates_and_indexes_uncached().keys()))


@cache.cached(key_prefix="Dates")
def get_available_dates_and_indexes() -> dict[date, int]:
    """Returns a cached dictionary of available dates and their column indexes.

    The result is cached because calls are expensive."""
    return get_available_dates_and_indexes_uncached()


def get_schedule_unformatted_internal(date_str: str, cached: bool = True) -> list[str]:
    """Gets the slots for a date.
    Raises ValueError if the date is invalid, or IndexError if it does not exist."""
    worksheet = __ensure_worksheet()

    date_requested = date.fromisoformat(date_str)
    available_dates = (
        get_available_dates_and_indexes()
        if cached
        else get_available_dates_and_indexes_uncached()
    )
    date_col = available_dates.get(date_requested)
    if not date_col:
        raise IndexError("Date not found")

    return [str(v) for v in worksheet.col_values(date_col)[1:]]
