"""Tests for the Kblue API client."""

from __future__ import annotations

import asyncio
from http import HTTPStatus

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.kblue.api import (
    KblueApi,
    KblueApiError,
    KblueAuthenticationError,
    format_setpoint,
    measurement_value,
)
from custom_components.kblue.const import API_BASE_URL

from .conftest import PASSWORD, TOKEN, URL_LOGIN, URL_PLANTS, USERNAME, plants_payload


@pytest.mark.parametrize(
    ("value", "expected"),
    [(19.5, "+19.5"), (7, "+07.0"), (21.04, "+21.0"), (35, "+35.0")],
)
def test_format_setpoint(value: float, expected: str) -> None:
    """Setpoints use the format of the official app."""
    assert format_setpoint(value) == expected


@pytest.mark.parametrize(
    ("measurement", "expected"),
    [
        ({"stringVal": "1", "doubleVal": 1.0, "intVal": None}, "1"),
        ({"stringVal": None, "doubleVal": 19.5, "intVal": None}, "19.5"),
        ({"stringVal": None, "doubleVal": None, "intVal": 3}, "3"),
        ({"stringVal": None, "doubleVal": None, "intVal": None}, None),
    ],
)
def test_measurement_value(measurement: dict, expected: str | None) -> None:
    """stringVal wins; a missing value stays None."""
    assert measurement_value(measurement) == expected


async def test_token_header_and_login_once(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The token goes in X-Auth-Token and the login is reused."""
    aioclient_mock.post(URL_LOGIN, json={"token": TOKEN, "privacyAccepted": True})
    aioclient_mock.get(URL_PLANTS, json=plants_payload())
    api = KblueApi(async_get_clientsession(hass), USERNAME, PASSWORD)
    await api.async_get_plants()
    await api.async_get_plants()

    logins = [call for call in aioclient_mock.mock_calls if str(call[1]) == URL_LOGIN]
    assert len(logins) == 1
    assert logins[0][2] == {"username": USERNAME, "password": PASSWORD}
    plants_calls = [c for c in aioclient_mock.mock_calls if str(c[1]) == URL_PLANTS]
    assert [call[3]["X-Auth-Token"] for call in plants_calls] == [TOKEN, TOKEN]


async def test_expired_token_logs_in_again(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A 401 on a request triggers one new login and one retry."""
    answers = iter(
        [
            AiohttpClientMockResponse(
                "GET", URL_PLANTS, status=HTTPStatus.UNAUTHORIZED
            ),
            AiohttpClientMockResponse("GET", URL_PLANTS, json=plants_payload()),
        ]
    )

    async def plants_side_effect(method, url, data):
        return next(answers)

    aioclient_mock.post(URL_LOGIN, json={"token": TOKEN, "privacyAccepted": True})
    aioclient_mock.get(URL_PLANTS, side_effect=plants_side_effect)
    api = KblueApi(async_get_clientsession(hass), USERNAME, PASSWORD)
    plants = await api.async_get_plants()

    assert plants[0]["id"] == "plant-1"
    logins = [call for call in aioclient_mock.mock_calls if str(call[1]) == URL_LOGIN]
    assert len(logins) == 2


async def test_rejected_login(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Bad credentials raise an authentication error."""
    aioclient_mock.post(URL_LOGIN, status=401, json={"errors": ["Bad credentials"]})
    api = KblueApi(async_get_clientsession(hass), USERNAME, PASSWORD)
    with pytest.raises(KblueAuthenticationError):
        await api.async_get_plants()


async def test_forbidden_is_not_an_authentication_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A 403 on a command is a rejected request, not expired credentials."""
    url = f"{API_BASE_URL}v2/scenes/execute/scene-1"
    aioclient_mock.post(URL_LOGIN, json={"token": TOKEN, "privacyAccepted": True})
    aioclient_mock.post(url, status=403, text="x" * 500)
    api = KblueApi(async_get_clientsession(hass), USERNAME, PASSWORD)
    with pytest.raises(KblueApiError) as err:
        await api.async_execute_scene("scene-1")
    assert err.value.status == 403
    assert len(str(err.value)) < 250
    logins = [call for call in aioclient_mock.mock_calls if str(call[1]) == URL_LOGIN]
    assert len(logins) == 1


async def test_concurrent_expired_requests_log_in_once(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Two requests that find the session expired share one new login."""
    tokens = iter(["old-token", "new-token"])

    async def login(method, url, data):
        return AiohttpClientMockResponse(
            method, url, json={"token": next(tokens), "privacyAccepted": True}
        )

    async def plants(method, url, data):
        # The mock passes no headers: answer by the token the client holds now.
        if api._token == "old-token":
            return AiohttpClientMockResponse(
                method, url, status=HTTPStatus.UNAUTHORIZED
            )
        return AiohttpClientMockResponse(method, url, json=plants_payload())

    aioclient_mock.post(URL_LOGIN, side_effect=login)
    aioclient_mock.get(URL_PLANTS, side_effect=plants)
    api = KblueApi(async_get_clientsession(hass), USERNAME, PASSWORD)
    await api.async_login()

    results = await asyncio.gather(api.async_get_plants(), api.async_get_plants())

    assert all(result[0]["id"] == "plant-1" for result in results)
    logins = [call for call in aioclient_mock.mock_calls if str(call[1]) == URL_LOGIN]
    assert len(logins) == 2
    assert api._token == "new-token"
