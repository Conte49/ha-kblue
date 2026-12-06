"""Fixtures for the Kblue tests. All data here is made up."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import patch

from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.kblue.const import API_BASE_URL, DOMAIN

USERNAME = "user@example.com"
PASSWORD = "secret-password"
TOKEN = "test-token"

PLANT_ID = "plant-1"
PROBE = "probe-1"
SHUTTER = "shutter-1"
BLIND = "blind-1"
SCENE_ID = "scene-1"

URL_LOGIN = f"{API_BASE_URL}auth/v2"
URL_PLANTS = f"{API_BASE_URL}plants"
URL_TREE = f"{API_BASE_URL}v2/plants/{PLANT_ID}/tree"
URL_MEASUREMENTS = f"{API_BASE_URL}v2/devices/{PLANT_ID}/resourceidslasts/parameters"
URL_THERMOSTAT_SETTINGS = f"{API_BASE_URL}thermostats/{PLANT_ID}/{PROBE}/sendCommand/02"
URL_THERMOSTAT_SCHEDULE = f"{API_BASE_URL}thermostats/{PLANT_ID}/{PROBE}/sendCommand/03"
URL_THERMOSTAT_HEATING = f"{API_BASE_URL}thermostats/{PLANT_ID}/{PROBE}/sendCommand/10"
URL_THERMOSTAT_COOLING = f"{API_BASE_URL}thermostats/{PLANT_ID}/{PROBE}/sendCommand/11"
URL_SCENE = f"{API_BASE_URL}v2/scenes/execute/{SCENE_ID}"


def device_command_url(serial: str, topic: str) -> str:
    """Return the URL of a device command."""
    return f"{API_BASE_URL}v2/devices/{serial}/sendCommand/{topic}"


def plants_payload() -> dict[str, Any]:
    """Return a plants answer like the cloud sends it."""
    return {
        "data": [
            {
                "id": PLANT_ID,
                "name": "Home",
                "lat": "0",
                "lng": "0",
                "thermostats": [],
                "diverters": [],
                "probes": [
                    {
                        "id": "d1",
                        "name": "Living room thermostat",
                        "serial": PROBE,
                        "isHub": False,
                        "deviceEnvironmentId": "room-1",
                        "deviceType": "PROBE",
                    }
                ],
                "shutters": [
                    {
                        "id": "d2",
                        "name": "Living room shutter",
                        "serial": SHUTTER,
                        "isHub": False,
                        "deviceEnvironmentId": "room-1",
                        "deviceType": "SHUTTER",
                    }
                ],
                "blinds": [
                    {
                        "id": "d3",
                        "name": "Kitchen blind",
                        "serial": BLIND,
                        "isHub": False,
                        "deviceEnvironmentId": None,
                        "deviceType": "BLIND",
                    }
                ],
                "automationsSC": [],
                "automationsHV": [],
                "scenesButtons": [],
                "scenes": [
                    {
                        "id": SCENE_ID,
                        "name": "All open",
                        "cronExpression": None,
                        "sceneCommands": [],
                    }
                ],
            }
        ]
    }


def tree_payload() -> dict[str, Any]:
    """Return a plant tree answer."""
    return {
        "data": {
            "groups": {},
            "environments": {
                "room-1": {"id": "room-1", "name": "Living room", "type": "ENVIRONMENT"}
            },
        }
    }


def measurement(serial: str, parameter: str, value: str) -> dict[str, Any]:
    """Return one measurement like the cloud sends it."""
    try:
        double: float | None = float(value)
    except ValueError:
        double = None
    return {
        "parameter": parameter,
        "resId": serial,
        "stringVal": value,
        "doubleVal": double,
        "intVal": None,
        "when": 1700000000,
    }


DEFAULT_VALUES: dict[str, dict[str, str]] = {
    PROBE: {
        "temperature": "20.3",
        "currentsetpoint": "19.5",
        "mode": "1",
        "program": "0",
        "status": "1",
        "scale": "0",
        "fancoil": "0",
        "prog0": "0;Winter;0;0",
        "prog1": "1;Summer;1;0",
        "prog2": "2;Program 1;0;0",
        **{
            f"progDay{day}": f"0;{day};2;5:59;1;20:59" + ";2;23:59" * 6
            for day in range(7)
        },
        "heatingtempcomfort": "19.5",
        "heatingtempcomfortplus": "21",
        "heatingtempeconomy": "17.5",
        "heatingtempnight": "18.5",
        "tempantifreeze": "7",
        "tempeconomyplus": "16",
        "heatinggeoinhome": "0",
        "heatinggeoouthome": "0",
        "heatingtype": "0",
        "coolingtempcomfort": "24",
        "coolingtempcomfortplus": "23",
        "coolingtempeconomy": "27",
        "coolingtempnight": "25",
        "coolinggeoinhome": "0",
        "coolinggeoouthome": "0",
        "coolingtype": "0",
    },
    SHUTTER: {"value": "40", "targetValue": "40", "statoTapparella": "0"},
    BLIND: {"value": "0", "targetValue": "0", "statoTapparella": "0"},
}


def measurements_payload(values: dict[str, dict[str, str]]) -> dict[str, Any]:
    """Return a measurements answer for the given values."""
    return {
        "devicesMeasurements": {
            serial: [measurement(serial, key, value) for key, value in params.items()]
            for serial, params in values.items()
        }
    }


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(
    enable_custom_integrations: None,
) -> Generator[None]:
    """Load the integration from custom_components."""
    yield


@pytest.fixture
def device_values() -> dict[str, dict[str, str]]:
    """Return the values the mocked cloud reports; tests may change them."""
    return {serial: dict(values) for serial, values in DEFAULT_VALUES.items()}


@pytest.fixture
def mock_cloud(
    aioclient_mock: AiohttpClientMocker, device_values: dict[str, dict[str, str]]
) -> AiohttpClientMocker:
    """Mock the cloud endpoints used at setup and while polling."""
    aioclient_mock.post(URL_LOGIN, json={"token": TOKEN, "privacyAccepted": True})
    aioclient_mock.get(URL_PLANTS, json=plants_payload())
    aioclient_mock.get(URL_TREE, json=tree_payload())

    async def measurements(
        method: str, url: Any, data: Any
    ) -> AiohttpClientMockResponse:
        # Built at request time, so tests can change device_values first.
        return AiohttpClientMockResponse(
            method, url, json=measurements_payload(device_values)
        )

    aioclient_mock.post(URL_MEASUREMENTS, side_effect=measurements)
    return aioclient_mock


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return a config entry for the test account."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=USERNAME,
        unique_id=USERNAME,
        data={CONF_USERNAME: USERNAME, CONF_PASSWORD: PASSWORD},
    )


@pytest.fixture
def mock_setup_entry() -> Generator[None]:
    """Skip the entry setup in config flow tests."""
    with patch("custom_components.kblue.async_setup_entry", return_value=True):
        yield


def calls_to(aioclient_mock: AiohttpClientMocker, method: str, url: str) -> list[Any]:
    """Return the JSON bodies sent with a method to a URL."""
    return [
        data
        for call_method, call_url, data, _ in aioclient_mock.mock_calls
        if call_method.upper() == method and str(call_url) == url
    ]


def entity_id(hass: HomeAssistant, domain: str, unique_id: str) -> str:
    """Return the entity id of an entity of this integration."""
    found = er.async_get(hass).async_get_entity_id(domain, DOMAIN, unique_id)
    assert found is not None, f"no {domain} entity with unique id {unique_id}"
    return found


def device(hass: HomeAssistant, entry_id: str, identifier: str) -> dr.DeviceEntry:
    """Return the device of this integration with the given identifier."""
    devices = dr.async_get(hass).async_get_devices(
        identifiers={(DOMAIN, identifier)}, config_entry_id=entry_id
    )
    assert len(devices) == 1
    return devices[0]
