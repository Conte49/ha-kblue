"""Tests for the Kblue config flow."""

from __future__ import annotations

import aiohttp
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.kblue.const import DOMAIN

from .conftest import (
    PASSWORD,
    TOKEN,
    URL_LOGIN,
    URL_PLANTS,
    USERNAME,
    plants_payload,
)

pytestmark = pytest.mark.usefixtures("mock_setup_entry")

USER_INPUT = {CONF_USERNAME: USERNAME, CONF_PASSWORD: PASSWORD}


async def test_user_flow(hass: HomeAssistant, mock_cloud: AiohttpClientMocker) -> None:
    """A valid account creates an entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_USERNAME: f"  {USERNAME.upper()} ", CONF_PASSWORD: PASSWORD},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == USERNAME.upper()
    assert result["data"] == {CONF_USERNAME: USERNAME.upper(), CONF_PASSWORD: PASSWORD}
    assert result["result"].unique_id == USERNAME


@pytest.mark.parametrize(
    ("login", "plants", "error"),
    [
        (
            {"status": 401, "json": {"errors": ["Bad credentials"]}},
            None,
            "invalid_auth",
        ),
        ({"exc": aiohttp.ClientError()}, None, "cannot_connect"),
        ({"status": 500}, None, "cannot_connect"),
        (
            {"json": {"token": TOKEN, "privacyAccepted": False}},
            None,
            "privacy_not_accepted",
        ),
        ({"json": {"privacyAccepted": True}}, None, "unknown"),
        (
            {"json": {"token": TOKEN, "privacyAccepted": True}},
            {"data": []},
            "no_plants",
        ),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    login: dict,
    plants: dict | None,
    error: str,
) -> None:
    """Errors are shown on the form, and the flow can recover."""
    aioclient_mock.post(URL_LOGIN, **login)
    if plants is not None:
        aioclient_mock.get(URL_PLANTS, json=plants)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    aioclient_mock.clear_requests()
    aioclient_mock.post(URL_LOGIN, json={"token": TOKEN, "privacyAccepted": True})
    aioclient_mock.get(URL_PLANTS, json=plants_payload())
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_already_configured(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """The same account cannot be added twice."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_flow(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """A new password is stored by the reauth flow."""
    config_entry.add_to_hass(hass)
    result = await config_entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: "new-password"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_PASSWORD] == "new-password"


async def test_reauth_flow_invalid(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """A wrong password keeps the form open."""
    aioclient_mock.post(URL_LOGIN, status=401)
    config_entry.add_to_hass(hass)
    result = await config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: "wrong"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
    assert config_entry.data[CONF_PASSWORD] == PASSWORD
