from flask import Blueprint, abort

from server.api import (
    get_available_dates_and_indexes,
    get_schedule_unformatted_internal,
)
from server.extensions import cache, is_time_slot_open, time_slot_to_str, time_slots

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.get("/dates")
def _get_available_dates_str() -> list[str]:
    """Gets a list of all available dates. Depends on the cache from get_available_dates_and_indexes()."""
    return [k.isoformat() for k in get_available_dates_and_indexes()]


@api_bp.get("/schedule/<path:date_str>")
@cache.memoize()
def __get_public_schedule(date_str: str) -> dict[str, bool]:
    """Gets the schedule for a specific date string.

    Arguments:
        date_str: The date string to get the schedule for.

    Returns:
        A public version of the schedule as a dictionary.
        The key is a string with the time, and the value is True if it is available or False otherwise.
    """
    try:
        slots = get_schedule_unformatted_internal(date_str)
    except ValueError:
        abort(403, "Invalid date string.")
    except IndexError:
        abort(404, "Date not found.")
    availability: list[str] = [str(v or "").strip() for v in slots]
    available_times = [time_slot_to_str(t) for t in time_slots()]
    assert availability is not list[str]
    output: dict[str, bool] = {
        available_times[i]: is_time_slot_open(value)
        for i, value in enumerate(availability)
        if i < len(available_times)
    }
    return output
