"""Tests for the Kblue thermostats."""

from __future__ import annotations

from homeassistant.components.climate import (
    ATTR_CURRENT_TEMPERATURE,
    ATTR_HVAC_MODE,
    ATTR_HVAC_MODES,
    ATTR_MAX_TEMP,
    ATTR_MIN_TEMP,
    ATTR_PRESET_MODE,
    ATTR_PRESET_MODES,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_PRESET_MODE,
    SERVICE_SET_TEMPERATURE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    HVACMode,
)
from homeassistant.components.climate import (
    DOMAIN as CLIMATE_DOMAIN,
)
from homeassistant.const import ATTR_ENTITY_ID, ATTR_TEMPERATURE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from . import setup_integration
from .conftest import PROBE, URL_THERMOSTAT_SETTINGS, calls_to, entity_id


async def test_state(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """The state reflects status, mode, program and temperatures."""
    await setup_integration(hass, config_entry)
    state = hass.states.get(entity_id(hass, CLIMATE_DOMAIN, PROBE))
    assert state.state == HVACMode.HEAT
    assert state.attributes[ATTR_HVAC_MODES] == [HVACMode.OFF, HVACMode.HEAT]
    assert state.attributes[ATTR_CURRENT_TEMPERATURE] == 20.3
    assert state.attributes[ATTR_TEMPERATURE] == 19.5
    assert state.attributes[ATTR_PRESET_MODE] == "auto"
    assert state.attributes[ATTR_PRESET_MODES] == [
        "auto",
        "manual",
        "temporary_manual",
        "antifreeze",
    ]
    assert state.attributes[ATTR_MIN_TEMP] == 5
    assert state.attributes[ATTR_MAX_TEMP] == 35

    sensor = hass.states.get(entity_id(hass, "sensor", f"{PROBE}_temperature"))
    assert sensor.state == "20.3"
    assert sensor.attributes["unit_of_measurement"] == "°C"


@pytest.mark.parametrize(
    ("values", "hvac_mode", "preset"),
    [
        ({"status": "0"}, HVACMode.OFF, "auto"),
        ({"status": "2"}, HVACMode.HEAT, "antifreeze"),
        ({"mode": "0"}, HVACMode.HEAT, "manual"),
        ({"mode": "2.0"}, HVACMode.HEAT, "temporary_manual"),
        ({"program": "1"}, HVACMode.COOL, "auto"),
    ],
)
async def test_modes(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
    values: dict[str, str],
    hvac_mode: HVACMode,
    preset: str,
) -> None:
    """Status and mode map to HVAC mode and preset; program 1 cools."""
    device_values[PROBE].update(values)
    await setup_integration(hass, config_entry)
    state = hass.states.get(entity_id(hass, CLIMATE_DOMAIN, PROBE))
    assert state.state == hvac_mode
    assert state.attributes[ATTR_PRESET_MODE] == preset


async def test_cooling_program_has_no_antifreeze(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
) -> None:
    """Antifreeze exists only for heating programs."""
    device_values[PROBE]["program"] = "1"
    await setup_integration(hass, config_entry)
    state = hass.states.get(entity_id(hass, CLIMATE_DOMAIN, PROBE))
    assert state.attributes[ATTR_HVAC_MODES] == [HVACMode.OFF, HVACMode.COOL]
    assert "antifreeze" not in state.attributes[ATTR_PRESET_MODES]


async def test_fahrenheit(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
) -> None:
    """A thermostat set to Fahrenheit reports Fahrenheit values."""
    device_values[PROBE].update(scale="1", temperature="68.0")
    await setup_integration(hass, config_entry)
    sensor = hass.states.get(entity_id(hass, "sensor", f"{PROBE}_temperature"))
    assert sensor.attributes["unit_of_measurement"] == "°C"
    assert float(sensor.state) == pytest.approx(20.0)


@pytest.mark.parametrize(
    ("values", "service", "data", "expected"),
    [
        # Automatic mode switches to temporary manual, as in the app.
        (
            {},
            SERVICE_SET_TEMPERATURE,
            {ATTR_TEMPERATURE: 21.5},
            {"status": 1, "mode": 2, "currentsetpoint": "+21.5"},
        ),
        # Manual mode keeps manual.
        (
            {"mode": "0"},
            SERVICE_SET_TEMPERATURE,
            {ATTR_TEMPERATURE: 7},
            {"status": 1, "mode": 0, "currentsetpoint": "+07.0"},
        ),
        # Temperature together with an HVAC mode turns the thermostat on.
        (
            {"status": "0"},
            SERVICE_SET_TEMPERATURE,
            {ATTR_TEMPERATURE: 20, ATTR_HVAC_MODE: HVACMode.HEAT},
            {"status": 1, "mode": 2, "currentsetpoint": "+20.0"},
        ),
        (
            {},
            SERVICE_SET_HVAC_MODE,
            {ATTR_HVAC_MODE: HVACMode.OFF},
            {"status": 0, "mode": 1, "currentsetpoint": "+19.5"},
        ),
        (
            {"status": "0"},
            SERVICE_SET_HVAC_MODE,
            {ATTR_HVAC_MODE: HVACMode.HEAT},
            {"status": 1, "mode": 1, "currentsetpoint": "+19.5"},
        ),
        (
            {},
            SERVICE_TURN_OFF,
            {},
            {"status": 0, "mode": 1, "currentsetpoint": "+19.5"},
        ),
        (
            {"status": "0"},
            SERVICE_TURN_ON,
            {},
            {"status": 1, "mode": 1, "currentsetpoint": "+19.5"},
        ),
        (
            {},
            SERVICE_SET_PRESET_MODE,
            {ATTR_PRESET_MODE: "manual"},
            {"status": 1, "mode": 0, "currentsetpoint": "+19.5"},
        ),
        (
            {},
            SERVICE_SET_PRESET_MODE,
            {ATTR_PRESET_MODE: "antifreeze"},
            {"status": 2, "mode": 1, "currentsetpoint": "+19.5"},
        ),
        # Leaving antifreeze turns the thermostat back on.
        (
            {"status": "2"},
            SERVICE_SET_PRESET_MODE,
            {ATTR_PRESET_MODE: "auto"},
            {"status": 1, "mode": 1, "currentsetpoint": "+19.5"},
        ),
    ],
)
async def test_commands(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
    values: dict[str, str],
    service: str,
    data: dict,
    expected: dict,
) -> None:
    """Each service sends the full settings group with the right changes."""
    device_values[PROBE].update(values)
    mock_cloud.post(URL_THERMOSTAT_SETTINGS, json={"data": {}})
    await setup_integration(hass, config_entry)
    await hass.services.async_call(
        CLIMATE_DOMAIN,
        service,
        {ATTR_ENTITY_ID: entity_id(hass, CLIMATE_DOMAIN, PROBE), **data},
        blocking=True,
    )
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_SETTINGS) == [
        {"program": 0, "fancoil": "0", **expected}
    ]


async def test_state_updates_after_command(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """The new settings show at once, before the next poll."""
    mock_cloud.post(URL_THERMOSTAT_SETTINGS, json={"data": {}})
    await setup_integration(hass, config_entry)
    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_TEMPERATURE,
        {ATTR_ENTITY_ID: entity_id(hass, CLIMATE_DOMAIN, PROBE), ATTR_TEMPERATURE: 22},
        blocking=True,
    )
    state = hass.states.get(entity_id(hass, CLIMATE_DOMAIN, PROBE))
    assert state.attributes[ATTR_TEMPERATURE] == 22
    assert state.attributes[ATTR_PRESET_MODE] == "temporary_manual"


@pytest.mark.parametrize(
    ("values", "service", "data"),
    [
        ({"status": "0"}, SERVICE_SET_TEMPERATURE, {ATTR_TEMPERATURE: 21}),
        ({"status": "2"}, SERVICE_SET_TEMPERATURE, {ATTR_TEMPERATURE: 21}),
        ({}, SERVICE_SET_HVAC_MODE, {ATTR_HVAC_MODE: HVACMode.COOL}),
        ({"program": "1"}, SERVICE_SET_PRESET_MODE, {ATTR_PRESET_MODE: "antifreeze"}),
    ],
)
async def test_invalid_requests(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
    values: dict[str, str],
    service: str,
    data: dict,
) -> None:
    """Requests the thermostat cannot honour are refused without a command."""
    device_values[PROBE].update(values)
    await setup_integration(hass, config_entry)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            service,
            {ATTR_ENTITY_ID: entity_id(hass, CLIMATE_DOMAIN, PROBE), **data},
            blocking=True,
        )
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_SETTINGS) == []


async def test_unknown_state_sends_nothing(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
) -> None:
    """Without the full settings group no partial command is sent."""
    del device_values[PROBE]["fancoil"]
    await setup_integration(hass, config_entry)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_TURN_OFF,
            {ATTR_ENTITY_ID: entity_id(hass, CLIMATE_DOMAIN, PROBE)},
            blocking=True,
        )
    assert calls_to(mock_cloud, "POST", URL_THERMOSTAT_SETTINGS) == []
