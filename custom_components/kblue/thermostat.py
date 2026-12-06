"""Programs, weekly schedules and settings groups of Kosmos thermostats.

Formats, as the thermostat reports them and the official app writes them:

- progN: "index;name;type;0", type 0 heating, 1 cooling.
- progDayD: "program;day;L;HH:MM;L;HH:MM;..." with eight (level, end time)
  slots. A slot ends at its time; the last active one ends at 23:59 and the
  remaining slots repeat 23:59. Day 0 is Sunday.
- completeschedule (topic 03): "index;name;type;0" followed by the slots of
  the seven days, Sunday first, each slot written as ";L;HH:MM".
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, time

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .api import KblueError, format_setpoint
from .const import (
    COOLING_GROUP_INTS,
    COOLING_LEVEL_PARAMS,
    COOLING_LEVELS,
    DAY_PARAMS,
    DOMAIN,
    HEATING_GROUP_INTS,
    HEATING_LEVEL_PARAMS,
    HEATING_LEVELS,
    PARAM_FANCOIL,
    PARAM_MODE,
    PARAM_PROGRAM,
    PARAM_SETPOINT,
    PARAM_STATUS,
    SCHEDULE_MIN_SLOT_MINUTES,
    SCHEDULE_SLOTS,
    THERMOSTAT_TOPIC_COOLING,
    THERMOSTAT_TOPIC_HEATING,
    THERMOSTAT_TOPIC_SCHEDULE,
)
from .coordinator import KblueCoordinator, KblueDevice

END_OF_DAY = time(23, 59)


def parse_int(value: str | None) -> int | None:
    """Parse an integer the cloud may send as "1" or "1.0"."""
    if value is None:
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def parse_float(value: str | None) -> float | None:
    """Parse a decimal number."""
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class Program:
    """A program of a thermostat."""

    index: int
    name: str
    cooling: bool

    @property
    def levels(self) -> dict[int, str]:
        """Return the levels a schedule of this program can use."""
        return COOLING_LEVELS if self.cooling else HEATING_LEVELS

    @property
    def header(self) -> str:
        """Return the program part of a complete schedule."""
        return f"{self.index};{self.name};{1 if self.cooling else 0};0"


@dataclass(frozen=True, slots=True)
class Slot:
    """A part of a day: a level until an end time, that minute included."""

    level: int
    until: time


def parse_program(value: str | None) -> Program | None:
    """Parse a progN value."""
    fields = value.split(";") if value else []
    if len(fields) < 3:
        return None
    index = parse_int(fields[0])
    if index is None:
        return None
    return Program(index=index, name=fields[1], cooling=fields[2] != "0")


def programs(values: Mapping[str, str]) -> dict[int, Program]:
    """Return the programs of a thermostat, by index."""
    result: dict[int, Program] = {}
    for index in range(6):
        program = parse_program(values.get(f"prog{index}"))
        if program is not None and program.index == index:
            result[index] = program
    return result


def active_program(values: Mapping[str, str]) -> Program | None:
    """Return the program in use."""
    index = parse_int(values.get(PARAM_PROGRAM))
    return programs(values).get(index) if index is not None else None


def parse_time(value: str) -> time | None:
    """Parse "5:59" or "05:59"."""
    hours, _, minutes = value.partition(":")
    try:
        return time(int(hours), int(minutes))
    except ValueError:
        return None


def format_time(value: time) -> str:
    """Format a time as the official app does, e.g. 05:59."""
    return f"{value.hour:02d}:{value.minute:02d}"


def parse_day(value: str | None) -> tuple[int, list[Slot]] | None:
    """Parse a progDayD value into (program index, active slots)."""
    fields = value.split(";") if value else []
    if len(fields) < 4 or len(fields) % 2:
        return None
    program = parse_int(fields[0])
    if program is None:
        return None
    slots: list[Slot] = []
    for level_text, until_text in zip(fields[2::2], fields[3::2], strict=True):
        level = parse_int(level_text)
        until = parse_time(until_text)
        if level is None or until is None:
            return None
        slots.append(Slot(level, until))
        if until == END_OF_DAY:
            break
    if not slots or slots[-1].until != END_OF_DAY:
        return None
    return program, slots


def week_schedule(
    values: Mapping[str, str], program: Program
) -> list[list[Slot]] | None:
    """Return the seven days of the active program, Sunday first.

    None when a day is missing or belongs to another program.
    """
    week: list[list[Slot]] = []
    for param in DAY_PARAMS:
        day = parse_day(values.get(param))
        if day is None or day[0] != program.index:
            return None
        week.append(day[1])
    return week


def slot_at(slots: list[Slot], moment: datetime) -> Slot:
    """Return the slot in use at a moment of its day.

    A slot ending at 05:59 is over once 05:59:00 has passed, as in the app.
    """
    now = moment.time()
    for slot in slots:
        if now <= slot.until:
            return slot
    return slots[-1]


def day_index(moment: datetime) -> int:
    """Return the schedule day of a moment: 0 is Sunday."""
    return (moment.weekday() + 1) % 7


def validate_slots(program: Program, slots: list[tuple[str, time]]) -> list[Slot]:
    """Turn (level name, end time) pairs into slots, or raise a validation error."""

    def invalid(reason: str) -> ServiceValidationError:
        return ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_schedule",
            translation_placeholders={"reason": reason},
        )

    if not 1 <= len(slots) <= SCHEDULE_SLOTS:
        raise invalid(f"a day has from 1 to {SCHEDULE_SLOTS} slots")
    level_index = {name: index for index, name in program.levels.items()}
    result: list[Slot] = []
    start = 0
    for name, until in slots:
        if name not in level_index:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="level_not_in_program",
                translation_placeholders={"level": name, "program": program.name},
            )
        until = until.replace(second=0, microsecond=0)
        end = until.hour * 60 + until.minute
        if end - start + 1 < SCHEDULE_MIN_SLOT_MINUTES:
            raise invalid(
                f"the slot ending at {format_time(until)} is shorter than "
                f"{SCHEDULE_MIN_SLOT_MINUTES} minutes"
            )
        result.append(Slot(level_index[name], until))
        start = end + 1
    if result[-1].until != END_OF_DAY:
        raise invalid("the last slot must end at 23:59")
    return result


def day_text(program: Program, day: int, slots: list[Slot]) -> str:
    """Return a progDayD value, padded to eight slots like the app does."""
    parts = [f"{slot.level};{format_time(slot.until)}" for slot in slots]
    parts += ["0;23:59"] * (SCHEDULE_SLOTS - len(parts))
    return f"{program.index};{day};" + ";".join(parts)


def complete_schedule(program: Program, week: list[list[Slot]]) -> str:
    """Return the completeschedule value for topic 03."""
    days = "".join(
        ";" + day_text(program, day, slots).split(";", 2)[2]
        for day, slots in enumerate(week)
    )
    return program.header + days


def command_error(err: KblueError) -> HomeAssistantError:
    """Return the error shown when the cloud refuses a command."""
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="command_failed",
        translation_placeholders={"error": str(err)},
    )


def state_unknown() -> HomeAssistantError:
    """Return the error shown when a settings group is incomplete."""
    return HomeAssistantError(
        translation_domain=DOMAIN, translation_key="state_unknown"
    )


async def async_send_settings(
    coordinator: KblueCoordinator,
    device: KblueDevice,
    *,
    status: int | None = None,
    mode: int | None = None,
    program: int | None = None,
    setpoint: float | None = None,
) -> None:
    """Send the settings group (topic 02), changing only the given fields.

    A partial group is never sent: the thermostat would take the gaps as new
    values.
    """
    values = (coordinator.data or {}).get(device.serial, {})
    current_status = parse_int(values.get(PARAM_STATUS))
    current_mode = parse_int(values.get(PARAM_MODE))
    current_program = parse_int(values.get(PARAM_PROGRAM))
    current_setpoint = parse_float(values.get(PARAM_SETPOINT))
    fancoil = values.get(PARAM_FANCOIL)
    if (
        current_status is None
        or current_mode is None
        or current_program is None
        or current_setpoint is None
        or fancoil is None
    ):
        raise state_unknown()
    new_status = current_status if status is None else status
    new_mode = current_mode if mode is None else mode
    new_program = current_program if program is None else program
    new_setpoint = current_setpoint if setpoint is None else round(setpoint, 1)
    try:
        await coordinator.api.async_send_thermostat_settings(
            device.plant_id,
            device.serial,
            status=new_status,
            mode=new_mode,
            program=new_program,
            setpoint=new_setpoint,
            fancoil=fancoil,
        )
    except KblueError as err:
        raise command_error(err) from err
    coordinator.async_set_local_values(
        device.serial,
        {
            PARAM_STATUS: str(new_status),
            PARAM_MODE: str(new_mode),
            PARAM_PROGRAM: str(new_program),
            PARAM_SETPOINT: str(new_setpoint),
        },
    )
    if new_program != current_program:
        # The thermostat reports the days of the new program at the next poll.
        await coordinator.async_request_refresh()


async def async_send_level_temperature(
    coordinator: KblueCoordinator,
    device: KblueDevice,
    *,
    cooling: bool,
    level: str,
    temperature: float,
) -> None:
    """Change the temperature of a level, sending its whole group (topic 10 or 11)."""
    values = (coordinator.data or {}).get(device.serial, {})
    level_params = COOLING_LEVEL_PARAMS if cooling else HEATING_LEVEL_PARAMS
    int_params = COOLING_GROUP_INTS if cooling else HEATING_GROUP_INTS
    payload: dict[str, str | int] = {}
    for param in int_params:
        # The official app sends 0 for these when the thermostat never reported them.
        number = parse_int(values.get(param, "0"))
        if number is None:
            raise state_unknown()
        payload[param] = number
    for name, param in level_params.items():
        current = parse_float(values.get(param))
        if current is None:
            raise state_unknown()
        payload[param] = format_setpoint(temperature if name == level else current)
    try:
        await coordinator.api.async_send_thermostat_command(
            device.plant_id,
            device.serial,
            THERMOSTAT_TOPIC_COOLING if cooling else THERMOSTAT_TOPIC_HEATING,
            payload,
        )
    except KblueError as err:
        raise command_error(err) from err
    coordinator.async_set_local_values(
        device.serial, {level_params[level]: str(round(temperature, 1))}
    )


async def async_send_schedule(
    coordinator: KblueCoordinator,
    device: KblueDevice,
    days: Mapping[int, list[tuple[str, time]]],
) -> None:
    """Replace some days of the active program and send the whole week (topic 03)."""
    values = (coordinator.data or {}).get(device.serial, {})
    program = active_program(values)
    week = week_schedule(values, program) if program is not None else None
    if program is None or week is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="schedule_unknown"
        )
    new_days = {day: validate_slots(program, slots) for day, slots in days.items()}
    for day, slots in new_days.items():
        week[day] = slots
    try:
        await coordinator.api.async_send_thermostat_command(
            device.plant_id,
            device.serial,
            THERMOSTAT_TOPIC_SCHEDULE,
            {"completeschedule": complete_schedule(program, week)},
        )
    except KblueError as err:
        raise command_error(err) from err
    coordinator.async_set_local_values(
        device.serial,
        {
            DAY_PARAMS[day]: day_text(program, day, slots)
            for day, slots in new_days.items()
        },
    )
