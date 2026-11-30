# TODO: Add stuff for admin panel
# Modifying schedules
# Adding days with a certain schedule
# Removing days that already passed
# Removing days
# ALSO: invalidate/clear cache after operations

from datetime import date, time, timedelta
from typing import ClassVar

import gspread
from flask import abort, current_app, flash, redirect, request, url_for
from flask_admin import AdminIndexView, BaseView, expose
from flask_login import current_user, login_required
from gspread.cell import Cell
from gspread.utils import ValueInputOption
from gspread.worksheet import Worksheet

from server.api import (
    get_available_dates,
    get_available_dates_internal,
    get_schedule,
    get_slots_internal,
)
from server.extensions import (
    DATES_ROW,
    SCHEDULE_TIME_SLOT_COUNT,
    TIMES_COLUMN,
    cache,
    parse_time_slot,
    schedule_index_to_time_slot,
    time_slot_to_schedule_index,
    time_slot_to_str,
    time_slots,
)


class SecureAdminIndexView(AdminIndexView):
    def is_accessible(self):
        return current_user.is_authenticated

    def inaccessible_callback(self, name, **kwargs):
        # redirect to login page if user doesn't have access
        return redirect(url_for("login", next=request.url))


class SchedulesView(BaseView):
    __SCOPES: ClassVar[list[str]] = ["https://www.googleapis.com/auth/spreadsheets"]
    __sheets_client = gspread.service_account(
        filename="admin_credentials.json", scopes=__SCOPES
    )
    _schedule_spreadsheet: gspread.Spreadsheet | None = None
    _schedule_worksheet: gspread.Worksheet | None = None

    def __init__(
        self,
        name: str | None = None,
        category: str | None = None,
        endpoint: str | None = None,
        url: str | None = None,
        static_folder: str | None = None,
        static_url_path: str | None = None,
        menu_class_name: str | None = None,
        menu_icon_type: str | None = None,
        menu_icon_value: str | None = None,
    ) -> None:
        super().__init__(
            name or "Turnos y horarios",
            category,
            endpoint,
            url or "schedules",
            static_folder,
            static_url_path,
            menu_class_name,
            menu_icon_type,
            menu_icon_value,
        )

    def is_accessible(self):
        return current_user.is_authenticated

    def inaccessible_callback(self, name, **kwargs):
        # redirect to login page if user doesn't have access
        return redirect(url_for("login", next=request.url))

    @staticmethod
    def get_next_date() -> date:
        return max(
            max(get_available_dates_internal().keys()) + timedelta(days=1), date.today()
        )

    @expose("/", methods=["GET", "POST"])
    @login_required
    def index(self):
        getData = True
        slots: dict[str, str | bool] = {}

        next_date = self.get_next_date()
        date_param_str: str | None = request.args.get("date")

        # Ensure we can only modify dates that exist or add the next date to the list
        if (
            date_param_str
            and date_param_str not in get_available_dates()
            and date_param_str != next_date.isoformat()
        ):
            abort(400, "Invalid date to edit/add")

        if request.method == "POST":
            modify = "modify" in request.form
            add = "add" in request.form
            delete = "delete" in request.form
            deleteOldDates = "deleteOldDates" in request.form
            if not (modify ^ add ^ delete ^ deleteOldDates):
                abort(422, "There must be exactly one operation per request.")

            date_param = None
            if date_param_str:
                try:
                    date_param = date.fromisoformat(date_param_str)
                except ValueError:
                    abort(422, "Invalid date param.")
            elif not deleteOldDates:
                abort(422, "Missing date query param.")

            new_slots_raw: dict[time, str] = {
                time: value
                for time in time_slots()
                if (value := request.form.get(time_slot_to_str(time)))
            }

            for k, value in new_slots_raw.items():
                slots[time_slot_to_str(k)] = parse_time_slot(value)

            if modify:
                assert date_param
                try:
                    self.update_schedule_all(date_param, new_slots_raw)
                    flash(f"{date_param} modificado correctamente.", category="info")
                except ValueError as e:
                    flash(f"No se pudo modificar {date_param}: {e}", category="error")
                getData = False
            elif add:
                assert date_param
                try:
                    self.add_next_date(date_param, new_slots_raw)
                    flash(f"{date_param} añadido correctamente.", category="info")
                except ValueError as e:
                    flash(f"No se pudo agregar {date_param}: {e}", category="error")
                # Add 1 day to the next date, so it points to a new date
                next_date = next_date + timedelta(days=1)
                getData = False
            elif delete:
                assert date_param
                try:
                    self.remove_date(date_param)
                    flash(f"{date_param} borrado correctamente.", category="info")
                except ValueError as e:
                    flash(f"No se pudo borrar {date_param}: {e}", category="error")
                return redirect(request.base_url)
            elif deleteOldDates:
                try:
                    dates_deleted = self.remove_past_dates()
                    flash(f"Fechas ya pasadas borradas correctamente. Borradas: {dates_deleted}.", category="info")
                except ValueError as e:
                    flash(
                        f"No se pudo borrar las fechas pasadas: {e}", category="error"
                    )
                return redirect(request.base_url)

        if getData:
            try:
                # Fill it with the data from the server
                slots = {
                    time_slot_to_str(schedule_index_to_time_slot(i)): parse_time_slot(
                        value
                    )
                    for i, value in enumerate(
                        get_slots_internal(date_param_str or date.today().isoformat())
                    )
                    if i < SCHEDULE_TIME_SLOT_COUNT
                }
            except (IndexError, ValueError):
                # Generate default slots for date
                slots = {
                    time_slot_to_str(t): "NODISP"
                    if t.hour < 14 or t.hour >= 21
                    else True
                    for t in time_slots()
                }
        assert slots

        available_dates = get_available_dates()
        return self.render(
            "admin/gsheets/index.html",
            time_slots=[time_slot_to_str(t) for t in time_slots()],
            default_time_slots_state=slots,
            available_dates=available_dates,
            next_date=next_date.isoformat(),
            can_delete=available_dates
            and date_param_str
            and (
                date.fromisoformat(date_param_str) < date.today()
                or available_dates[-1] == date_param_str
            ),
        )

    def __get_worksheet(self) -> gspread.Worksheet:
        if not self._schedule_worksheet:
            if not self._schedule_spreadsheet:
                spreadsheet_id: str | None = current_app.config.get(
                    "SCHEDULE_SPREADSHEET_ID"
                )
                if not spreadsheet_id:
                    raise ValueError(
                        "Missing config parameter: SCHEDULE_SPREADSHEET_ID"
                    )
                self._schedule_spreadsheet = self.__sheets_client.open_by_key(
                    spreadsheet_id
                )
            worksheet_name: str | None = current_app.config.get(
                "SCHEDULE_WORKSHEET_NAME"
            )
            if not worksheet_name:
                raise ValueError("Missing config parameter: SCHEDULE_WORKSHEET_NAME")
            self._schedule_worksheet = self._schedule_spreadsheet.worksheet(
                worksheet_name
            )

        return self._schedule_worksheet

    def add_next_date(self, new_date: date, new_schedule: dict[time, str]) -> None:
        worksheet = self.__get_worksheet()
        available_dates = get_available_dates_internal()
        if new_date in available_dates:
            raise ValueError("Date already exists")
        # len should return the next index in the list, and we offset it for google sheets
        # (because columns count up from 1, not 0)
        new_col_index = len(available_dates) + TIMES_COLUMN + 1
        new_column_label = self.__get_label_from_col_number(new_col_index)
        # copy formatting
        first_date_column_label = self.__get_label_from_col_number(TIMES_COLUMN + 1)
        worksheet.add_cols(1)
        print(first_date_column_label)
        print(new_column_label)
        worksheet.copy_range(
            f"{first_date_column_label}:{first_date_column_label}",
            f"{new_column_label}:{new_column_label}",
        )
        worksheet.update_cell(DATES_ROW, new_col_index, new_date.isoformat())
        self.__update_schedule_internal(worksheet, new_col_index, new_schedule)

        cache.delete_cached(get_available_dates_internal)

    @staticmethod
    def __find_insert_index(list: list[date], new: date) -> int:
        # We start at 0, in case there are no values
        mid = 0
        # Binary search
        l, r = 0, len(list) - 1
        while l <= r:
            mid = l + (r - l) // 2
            object_mid = list[mid]
            if object_mid < new:
                l = mid + 1
            elif object_mid > new:
                r = mid - 1
            else:
                return mid
        return l

    @staticmethod
    def __get_label_from_col_number(number: int) -> str:
        column_label = ""
        div = number
        while div:
            (div, mod) = divmod(div, 26)
            if mod == 0:
                mod = 26
                div -= 1
            column_label = chr(mod + 64) + column_label
        return column_label

    def update_schedule_all(self, date: date, new_schedule: dict[time, str]) -> None:
        """
        t:
            Either the index inside the list of the schedule or the time.
        new_value:
            True for available, False for not available. Otherwise it iwll set it to whatever string you give it."""

        worksheet = self.__get_worksheet()

        available_dates = get_available_dates_internal()
        col_index = available_dates.get(date)

        if not col_index:
            raise ValueError("Date does not exist")

        self.__update_schedule_internal(worksheet, col_index, new_schedule)
        cache.delete_memoized(get_schedule, date.isoformat())

    @staticmethod
    def __update_schedule_internal(
        worksheet: Worksheet, col_index: int, new_schedule: dict[time, str]
    ):
        worksheet.update_cells(
            [
                Cell(DATES_ROW + 1 + time_slot_to_schedule_index(t), col_index, v)
                for t, v in new_schedule.items()
            ],
            value_input_option=ValueInputOption.user_entered,
        )

    def update_schedule(self, date: date, t: int | time, new_value: bool | str) -> None:
        """
        t:
            Either the index inside the list of the schedule or the time.
        new_value:
            True for available, False for not available. Otherwise it iwll set it to whatever string you give it."""

        worksheet = self.__get_worksheet()

        if isinstance(t, int):
            row_index = t
        elif isinstance(t, time):
            row_index = time_slot_to_schedule_index(t)
        row_index += 1  # Everything in gsheets is 1-indexed
        row_index += DATES_ROW  # Offset by the dates row to start in the right place

        available_dates = get_available_dates_internal()
        col_index = available_dates.get(date)
        if not col_index:
            raise ValueError("Date does not exist")

        new_text: str
        if isinstance(new_value, str):
            new_text = new_value
        else:
            new_text = "LIBRE" if new_value else "RESERVADO"

        worksheet.update_cell(row_index, col_index, new_text)

        cache.delete_memoized(get_schedule, date.isoformat())

    def remove_past_dates(self) -> int:
        """Removes dates already passed, but ensures there's always one day left"""
        available_dates = get_available_dates_internal()
        today = date.today()
        dates_deleted = 0
        for i, date_to_check in enumerate(available_dates):
            # Delete old dates, but ensure one date is still left
            if date_to_check < today and i != len(available_dates) -1:
                self.remove_date(date_to_check)
                dates_deleted += 1
        return dates_deleted

    def remove_date(self, date: date) -> None:
        worksheet = self.__get_worksheet()
        col_index = get_available_dates().index(date.isoformat()) + TIMES_COLUMN + 1
        worksheet.delete_columns(col_index)
        cache.delete_cached(get_available_dates_internal)
