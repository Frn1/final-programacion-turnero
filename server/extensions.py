import typing
from collections.abc import Generator, Iterator
from datetime import UTC, date, datetime, time, timedelta
from math import floor

from flask_caching import Cache
from flask_login import LoginManager
from flask_wtf import CSRFProtect

if typing.TYPE_CHECKING:
    from _typeshed import Viewable

cache = Cache()

login_manager = LoginManager()

csrf = CSRFProtect()

DATES_ROW = 1
TIMES_COLUMN = 1


__STARTING_HOUR_FOR_SCHEDULE: int = 12
__STARTING_TIME_FOR_SCHEDULE: time = time(hour=__STARTING_HOUR_FOR_SCHEDULE)
__SLOTS_PER_HOUR = 2
__TIME_PER_SLOT: timedelta = timedelta(minutes=60 / __SLOTS_PER_HOUR)
SCHEDULE_TIME_SLOT_COUNT = 24


def schedule_index_to_time_slot(index: int) -> time:
    if index < 0 or index >= SCHEDULE_TIME_SLOT_COUNT:
        raise IndexError("index out of range")
    return (
        datetime.combine(date.min, __STARTING_TIME_FOR_SCHEDULE, tzinfo=UTC)
        + __TIME_PER_SLOT * index
    ).time()


def time_slot_to_schedule_index(t: time) -> int:
    hours = t.hour - __STARTING_HOUR_FOR_SCHEDULE
    if hours < 0:
        raise ValueError("Invalid time: Schedule has not started yet")
    index: int = hours * __SLOTS_PER_HOUR
    index += floor(60 * (t.minute / __TIME_PER_SLOT.total_seconds()))
    if index > SCHEDULE_TIME_SLOT_COUNT:
        raise ValueError("Invalid time: Schedule has ended")
    return index


def is_time_slot_open(value: str) -> bool:
    """Identifies if the time slot is open"""
    return value.lower() == "libre"


def parse_time_slot(value: str) -> bool | str:
    match value.lower():
        case "libre":
            return True
        case "reservado":
            return False
    return value


def time_slots() -> Generator[time]:
    for i in range(SCHEDULE_TIME_SLOT_COUNT):
        yield schedule_index_to_time_slot(i)


def time_slot_to_str(t: time) -> str:
    return t.strftime("%H:%M")


def lotus_serial_to_date(serial_number: float) -> date:
    # Base date for Excel (Windows) / Google Sheets
    base_date = datetime(1899, 12, 30)
    # Add the serial number as days
    result_datetime = base_date + timedelta(days=serial_number)
    return result_datetime.date()


def dates_to_str(dates: "Viewable[date]") -> Iterator[str]:
    for k in dates:
        yield k.isoformat()
