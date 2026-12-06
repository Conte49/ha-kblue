"""Tests for programs, schedules and level temperatures of the thermostats."""

from __future__ import annotations

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.number import (
    ATTR_VALUE,
    SERVICE_SET_VALUE,
)
from homeassistant.components.number import (
    DOMAIN as NUMBER_DOMAIN,
)
from homeassistant.components.select import (
    ATTR_OPTION,
    ATTR_OPTIONS,
    SERVICE_SELECT_OPTION,
)
from homeassistant.components.select import (
    DOMAIN as SELECT_DOMAIN,
)
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.kblue.const import DOMAIN
from custom_components.kblue.thermostat import async_send_level_temperature

from . import setup_integration
from .conftest import (
    PROBE,
    URL_THERMOSTAT_COOLING,
    URL_THERMOSTAT_HEATING,
    URL_THERMOSTAT_SCHEDULE,
    URL_THERMOSTAT_SETTINGS,
    calls_to,
    entity_id,
)

# A day as the official app writes it: three slots, padded to eight.
DEFAULT_DAY = ";2;05:59;1;20:59;2;23:59" + ";0;23:59" * 5


@pytest.fixture(autouse=True)
async def time_zone(hass: HomeAssistant) -> None:
    """Run the tests in the time zone of the thermostats."""
    await hass.config.async_set_time_zone("Europe/Rome")


async def test_scheduled_level(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The sensor shows the level the program asks for now."""
    freezer.move_to("2026-12-07 10:00:00+01:00")  # Monday
    await setup_integration(hass, config_entry)
    sensor = entity_id(hass, "sensor", f"{PROBE}_scheduled_level")
    state = hass.states.get(sensor)
    assert state.state == "comfort"
    assert state.attributes["program"] == "Winter"
    assert state.attributes["until"] == "20:59"
    assert state.attributes["schedule"]["monday"] == [
        {"level": "night", "until": "05:59"},
        {"level": "comfort", "until": "20:59"},
        {"level": "night", "until": "23:59"},
    ]
    assert list(state.attributes["schedule"]) == [
        "sunday",
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
    ]


async def test_scheduled_level_unknown(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
) -> None:
    """Days of another program leave the sensor unknown."""
    device_values[PROBE]["progDay3"] = "1;3;0;23:59"
    await setup_integration(hass, config_entry)
    state = hass.states.get(entity_id(hass, "sensor", f"{PROBE}_scheduled_level"))
    assert state.state == "unknown"


async def test_set_schedule(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The chosen days change; the whole week is sent like the app does."""
    freezer.move_to("2026-12-07 06:15:00+01:00")  # Monday
    mock_cloud.post(URL_THERMOSTAT_SCHEDULE, json={"data": {}})
    await setup_integration(hass, config_entry)
    await hass.services.async_call(
        DOMAIN,
        "set_schedule",
        {
            ATTR_ENTITY_ID: entity_id(hass, "climate", PROBE),
            "days": ["monday", "tuesday", "monday"],
            "slots": [
                {"level": "night", "until": "06:29"},
                {"level": "comfort_plus", "until": "08:00:00"},
                {"level": "economy", "until": "17:59"},
                {"level": "comfort", "until": "23:59"},
            ],
        },
        blocking=True,
    )
    new_day = ";2;06:29;4;08:00;3;17:59;1;23:59" + ";0;23:59" * 4
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_SCHEDULE) == [
        {
            "completeschedule": "0;Winter;0;0"
            + DEFAULT_DAY
            + new_day * 2
            + DEFAULT_DAY * 4
        }
    ]
    # The new slots show at once: at 06:15 on Monday the night slot is in use.
    state = hass.states.get(entity_id(hass, "sensor", f"{PROBE}_scheduled_level"))
    assert state.state == "night"
    assert state.attributes["until"] == "06:29"
    assert state.attributes["schedule"]["tuesday"][1] == {
        "level": "comfort_plus",
        "until": "08:00",
    }


@pytest.mark.parametrize(
    "slots",
    [
        [{"level": "comfort", "until": "22:00"}],
        [
            {"level": "comfort_plus", "until": "06:00"},
            {"level": "warm", "until": "23:59"},
        ],
    ],
)
async def test_set_schedule_invalid(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    slots: list[dict[str, str]],
) -> None:
    """An invalid day is refused and nothing is sent."""
    await setup_integration(hass, config_entry)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "set_schedule",
            {
                ATTR_ENTITY_ID: entity_id(hass, "climate", PROBE),
                "days": ["monday"],
                "slots": slots,
            },
            blocking=True,
        )
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_SCHEDULE) == []


async def test_set_schedule_without_known_week(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
) -> None:
    """Without the seven days of the active program nothing is sent."""
    del device_values[PROBE]["progDay6"]
    await setup_integration(hass, config_entry)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            "set_schedule",
            {
                ATTR_ENTITY_ID: entity_id(hass, "climate", PROBE),
                "days": ["monday"],
                "slots": [{"level": "comfort", "until": "23:59"}],
            },
            blocking=True,
        )
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_SCHEDULE) == []


async def test_program_select(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Choosing a program sends the settings group with the new program."""
    mock_cloud.post(URL_THERMOSTAT_SETTINGS, json={"data": {}})
    await setup_integration(hass, config_entry)
    select = entity_id(hass, SELECT_DOMAIN, f"{PROBE}_program")
    state = hass.states.get(select)
    assert state.state == "Winter"
    assert state.attributes[ATTR_OPTIONS] == ["Winter", "Summer", "Program 1"]

    await hass.services.async_call(
        SELECT_DOMAIN,
        SERVICE_SELECT_OPTION,
        {ATTR_ENTITY_ID: select, ATTR_OPTION: "Program 1"},
        blocking=True,
    )
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_SETTINGS) == [
        {
            "status": 1,
            "mode": 1,
            "program": 2,
            "currentsetpoint": "+19.5",
            "fancoil": "0",
        }
    ]


async def test_level_temperature(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """A level change sends the whole heating group, rounded to 0.5."""
    mock_cloud.post(URL_THERMOSTAT_HEATING, json={"data": {}})
    await setup_integration(hass, config_entry)
    number = entity_id(hass, NUMBER_DOMAIN, f"{PROBE}_heating_night")
    state = hass.states.get(number)
    assert state.state == "18.5"
    assert state.attributes["min"] == 0
    assert state.attributes["max"] == 34.5
    assert state.attributes["step"] == 0.5

    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: number, ATTR_VALUE: 18.8},
        blocking=True,
    )
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_HEATING) == [
        {
            "heatinggeoinhome": 0,
            "heatinggeoouthome": 0,
            "heatingtype": 0,
            "heatingtempcomfort": "+19.5",
            "heatingtempcomfortplus": "+21.0",
            "heatingtempeconomy": "+17.5",
            "heatingtempnight": "+19.0",
            "tempantifreeze": "+07.0",
            "tempeconomyplus": "+16.0",
        }
    ]
    assert hass.states.get(number).state == "19.0"


async def test_cooling_level_temperature(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
) -> None:
    """Cooling levels use topic 11; missing integers default to 0 like the app."""
    del device_values[PROBE]["coolingtype"]
    mock_cloud.post(URL_THERMOSTAT_COOLING, json={"data": {}})
    await setup_integration(hass, config_entry)
    coordinator = config_entry.runtime_data
    device = coordinator.structure.devices[PROBE]
    await async_send_level_temperature(
        coordinator, device, cooling=True, level="economy", temperature=26.5
    )
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_COOLING) == [
        {
            "coolinggeoinhome": 0,
            "coolinggeoouthome": 0,
            "coolingtype": 0,
            "coolingtempcomfort": "+24.0",
            "coolingtempcomfortplus": "+23.0",
            "coolingtempeconomy": "+26.5",
            "coolingtempnight": "+25.0",
        }
    ]


async def test_level_temperature_unknown(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
) -> None:
    """A missing temperature of the group blocks the command."""
    del device_values[PROBE]["tempeconomyplus"]
    await setup_integration(hass, config_entry)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            NUMBER_DOMAIN,
            SERVICE_SET_VALUE,
            {
                ATTR_ENTITY_ID: entity_id(
                    hass, NUMBER_DOMAIN, f"{PROBE}_heating_night"
                ),
                ATTR_VALUE: 19,
            },
            blocking=True,
        )
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_HEATING) == []
