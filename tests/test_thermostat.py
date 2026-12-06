"""Tests for the program and schedule helpers."""

from __future__ import annotations

from datetime import datetime, time

from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.kblue.select import program_labels
from custom_components.kblue.thermostat import (
    Program,
    Slot,
    active_program,
    complete_schedule,
    day_index,
    parse_day,
    programs,
    slot_at,
    validate_slots,
    week_schedule,
)

WINTER = Program(index=0, name="Winter", cooling=False)
SUMMER = Program(index=1, name="Summer", cooling=True)
DAY = [Slot(2, time(5, 59)), Slot(1, time(20, 59)), Slot(2, time(23, 59))]


@pytest.mark.parametrize(
    "text",
    [
        # As the thermostat reports it.
        "0;1;2;5:59;1;20:59;2;23:59;2;23:59;2;23:59;2;23:59;2;23:59;2;23:59",
        # As the official app writes it.
        "0;1;2;05:59;1;20:59;2;23:59;0;23:59;0;23:59;0;23:59;0;23:59;0;23:59",
    ],
)
def test_parse_day(text: str) -> None:
    """Both formats give the active slots and stop at 23:59."""
    assert parse_day(text) == (0, DAY)


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "0;1",
        "0;1;2;5:59",
        "0;1;x;23:59",
        "0;1;2;25:99",
        "0;1;2;23:59;1",
    ],
)
def test_parse_day_invalid(text: str | None) -> None:
    """Malformed days are ignored."""
    assert parse_day(text) is None


def test_programs() -> None:
    """Programs come from prog0..prog5; the active one from program."""
    values = {
        "program": "1",
        "prog0": "0;Winter;0;0",
        "prog1": "1;Summer;1;0",
        "prog2": "",
        "prog3": "9;Wrong index;0;0",
    }
    assert programs(values) == {0: WINTER, 1: SUMMER}
    assert active_program(values) == SUMMER
    assert SUMMER.levels == {0: "comfort", 1: "night", 2: "economy", 3: "comfort_plus"}
    assert active_program({**values, "program": "4"}) is None


def test_week_schedule_needs_seven_days_of_the_active_program() -> None:
    """A missing day or a day of another program gives no week."""
    days = {f"progDay{day}": f"0;{day};2;5:59;1;20:59;2;23:59" for day in range(7)}
    assert week_schedule(days, WINTER) == [DAY] * 7
    assert week_schedule({**days, "progDay3": "1;3;0;23:59"}, WINTER) is None
    del days["progDay6"]
    assert week_schedule(days, WINTER) is None


def test_complete_schedule() -> None:
    """The command matches what the official app sends."""
    day = ";2;05:59;1;20:59;2;23:59" + ";0;23:59" * 5
    assert complete_schedule(WINTER, [DAY] * 7) == "0;Winter;0;0" + day * 7


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (datetime(2026, 12, 7, 0, 0), DAY[0]),
        (datetime(2026, 12, 7, 5, 59, 0), DAY[0]),
        (datetime(2026, 12, 7, 5, 59, 30), DAY[1]),
        (datetime(2026, 12, 7, 20, 59), DAY[1]),
        (datetime(2026, 12, 7, 23, 59, 59), DAY[2]),
    ],
)
def test_slot_at(moment: datetime, expected: Slot) -> None:
    """A slot ends once its end minute has started to pass, as in the app."""
    assert slot_at(DAY, moment) == expected


def test_day_index() -> None:
    """Sunday is day 0."""
    assert day_index(datetime(2026, 12, 6)) == 0  # Sunday
    assert day_index(datetime(2026, 12, 7)) == 1  # Monday
    assert day_index(datetime(2026, 12, 12)) == 6  # Saturday


def test_validate_slots() -> None:
    """Valid slots become level indexes; seconds are dropped."""
    assert (
        validate_slots(
            WINTER,
            [
                ("night", time(5, 59, 30)),
                ("comfort", time(20, 59)),
                ("night", time(23, 59)),
            ],
        )
        == DAY
    )
    assert validate_slots(SUMMER, [("economy", time(23, 59))]) == [
        Slot(2, time(23, 59))
    ]


@pytest.mark.parametrize(
    ("program", "slots", "key"),
    [
        (WINTER, [], "invalid_schedule"),
        (
            WINTER,
            [("comfort", time(h, 0)) for h in range(1, 9)] + [("night", time(23, 59))],
            "invalid_schedule",
        ),
        (WINTER, [("comfort", time(22, 0))], "invalid_schedule"),
        (
            WINTER,
            [
                ("comfort", time(6, 0)),
                ("night", time(6, 10)),
                ("comfort", time(23, 59)),
            ],
            "invalid_schedule",
        ),
        (
            WINTER,
            [("comfort", time(8, 0)), ("night", time(7, 0)), ("comfort", time(23, 59))],
            "invalid_schedule",
        ),
        (
            WINTER,
            [("comfort", time(0, 10)), ("night", time(23, 59))],
            "invalid_schedule",
        ),
        (WINTER, [("warm", time(23, 59))], "level_not_in_program"),
        (SUMMER, [("antifreeze", time(23, 59))], "level_not_in_program"),
    ],
)
def test_validate_slots_errors(
    program: Program, slots: list[tuple[str, time]], key: str
) -> None:
    """Invalid days are refused with a clear reason."""
    with pytest.raises(ServiceValidationError) as err:
        validate_slots(program, slots)
    assert err.value.translation_key == key


def test_shortest_slots_are_accepted() -> None:
    """Slots of exactly 15 minutes are allowed, the first one included."""
    assert validate_slots(
        WINTER,
        [("comfort", time(0, 14)), ("night", time(0, 29)), ("comfort", time(23, 59))],
    ) == [Slot(1, time(0, 14)), Slot(2, time(0, 29)), Slot(1, time(23, 59))]


def test_program_labels() -> None:
    """Repeated names get a number so every option is unique."""
    available = {
        0: WINTER,
        2: Program(2, "Custom", False),
        3: Program(3, "Custom", False),
    }
    assert program_labels(available) == {0: "Winter", 2: "Custom (3)", 3: "Custom (4)"}
