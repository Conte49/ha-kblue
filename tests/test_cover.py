"""Tests for the Kblue covers."""

from __future__ import annotations

from homeassistant.components.cover import (
    ATTR_CURRENT_POSITION,
    ATTR_POSITION,
    SERVICE_CLOSE_COVER,
    SERVICE_OPEN_COVER,
    SERVICE_SET_COVER_POSITION,
    SERVICE_STOP_COVER,
    CoverState,
)
from homeassistant.components.cover import (
    DOMAIN as COVER_DOMAIN,
)
from homeassistant.const import ATTR_DEVICE_CLASS, ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from . import setup_integration
from .conftest import BLIND, SHUTTER, calls_to, device_command_url, entity_id


async def test_state(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Position, state and device class come from the cloud values."""
    await setup_integration(hass, config_entry)
    state = hass.states.get(entity_id(hass, COVER_DOMAIN, SHUTTER))
    assert state.state == CoverState.OPEN
    assert state.attributes[ATTR_CURRENT_POSITION] == 40
    assert state.attributes[ATTR_DEVICE_CLASS] == "shutter"

    blind = hass.states.get(entity_id(hass, COVER_DOMAIN, BLIND))
    assert blind.state == CoverState.CLOSED
    assert blind.attributes[ATTR_DEVICE_CLASS] == "blind"


@pytest.mark.parametrize(
    ("values", "expected_state", "expected_position"),
    [
        ({"value": "40", "statoTapparella": "1"}, CoverState.OPENING, 40),
        ({"value": "40", "statoTapparella": "2"}, CoverState.CLOSING, 40),
        (
            {"currentValue": "55", "value": "40", "targetValue": "90"},
            CoverState.OPEN,
            55,
        ),
        ({"targetValue": "100"}, CoverState.OPEN, 100),
    ],
)
async def test_motion_and_position(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    device_values: dict[str, dict[str, str]],
    values: dict[str, str],
    expected_state: str,
    expected_position: int,
) -> None:
    """Motion comes from statoTapparella; currentValue wins over value and target."""
    device_values[SHUTTER] = values
    await setup_integration(hass, config_entry)
    state = hass.states.get(entity_id(hass, COVER_DOMAIN, SHUTTER))
    assert state.state == expected_state
    assert state.attributes[ATTR_CURRENT_POSITION] == expected_position


@pytest.mark.parametrize(
    ("service", "data", "topic", "body"),
    [
        (SERVICE_SET_COVER_POSITION, {ATTR_POSITION: 90}, "12", {"targetValue": "90"}),
        (SERVICE_OPEN_COVER, {}, "12", {"targetValue": "100"}),
        (SERVICE_CLOSE_COVER, {}, "12", {"targetValue": "0"}),
        (SERVICE_STOP_COVER, {}, "13", {"stop": "1"}),
    ],
)
async def test_commands(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    service: str,
    data: dict,
    topic: str,
    body: dict,
) -> None:
    """Each service sends the command the official app sends."""
    url = device_command_url(SHUTTER, topic)
    mock_cloud.post(url, json={"data": {}})
    await setup_integration(hass, config_entry)
    await hass.services.async_call(
        COVER_DOMAIN,
        service,
        {ATTR_ENTITY_ID: entity_id(hass, COVER_DOMAIN, SHUTTER), **data},
        blocking=True,
    )
    assert calls_to(mock_cloud, "POST", url) == [
        {"deviceType": "SHUTTER", "parValues": body}
    ]


async def test_command_error(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """A rejected command raises an error in the service call."""
    mock_cloud.post(device_command_url(SHUTTER, "12"), status=400, text="bad")
    await setup_integration(hass, config_entry)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            COVER_DOMAIN,
            SERVICE_OPEN_COVER,
            {ATTR_ENTITY_ID: entity_id(hass, COVER_DOMAIN, SHUTTER)},
            blocking=True,
        )
