"""Tests for setting up and unloading the Kblue integration."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.kblue import async_remove_config_entry_device
from custom_components.kblue.const import DOMAIN

from . import setup_integration
from .conftest import (
    BLIND,
    PLANT_ID,
    PROBE,
    SCENE_ID,
    SHUTTER,
    URL_LOGIN,
    URL_PLANTS,
    device,
)


async def test_setup_and_unload(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The entry loads, creates its entities and devices, and unloads."""
    await setup_integration(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    assert "deprecated" not in caplog.text

    # Every entity id is derived from a distinct name: no "_2" suffixes.
    entity_ids = [
        entry.entity_id
        for entry in er.async_entries_for_config_entry(
            er.async_get(hass), config_entry.entry_id
        )
    ]
    assert not [eid for eid in entity_ids if eid.endswith("_2")]

    entities = {
        (entry.domain, entry.unique_id)
        for entry in er.async_entries_for_config_entry(
            er.async_get(hass), config_entry.entry_id
        )
    }
    assert entities == {
        ("climate", PROBE),
        ("sensor", f"{PROBE}_temperature"),
        ("sensor", f"{PROBE}_scheduled_level"),
        ("select", f"{PROBE}_program"),
        *(
            ("number", f"{PROBE}_heating_{level}")
            for level in (
                "comfort",
                "comfort_plus",
                "economy",
                "night",
                "antifreeze",
                "economy_plus",
            )
        ),
        *(
            ("number", f"{PROBE}_cooling_{level}")
            for level in ("comfort", "comfort_plus", "economy", "night")
        ),
        ("cover", SHUTTER),
        ("cover", BLIND),
        ("scene", f"scene_{SCENE_ID}"),
    }
    cooling = er.async_get(hass).async_get_entity_id(
        "number", DOMAIN, f"{PROBE}_cooling_comfort"
    )
    assert er.async_get(hass).async_get(cooling).disabled_by is not None

    plant = device(hass, config_entry.entry_id, PLANT_ID)
    assert plant.name == "Home"
    shutter = device(hass, config_entry.entry_id, SHUTTER)
    assert shutter.via_device_id == plant.id
    assert shutter.name == "Living room shutter"
    assert shutter.manufacturer == "Kblue"
    assert shutter.model == "Kosmos shutter"
    assert shutter.area_id == "living_room"
    assert device(hass, config_entry.entry_id, BLIND).area_id is None
    assert device(hass, config_entry.entry_id, PROBE).model == "Kosmos thermostat"

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_auth_failure_starts_reauth(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Rejected credentials stop the setup and ask for a new password."""
    aioclient_mock.post(URL_LOGIN, status=401)
    await setup_integration(hass, config_entry)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_setup_retry_when_cloud_is_down(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """A cloud error makes Home Assistant retry later."""
    aioclient_mock.post(URL_LOGIN, json={"token": "t", "privacyAccepted": True})
    aioclient_mock.get(URL_PLANTS, status=503)
    await setup_integration(hass, config_entry)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_remove_device(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Only devices the cloud no longer lists can be removed."""
    await setup_integration(hass, config_entry)
    shutter = device(hass, config_entry.entry_id, SHUTTER)
    assert not await async_remove_config_entry_device(hass, config_entry, shutter)

    gone = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={(DOMAIN, "removed-1")}
    )
    assert await async_remove_config_entry_device(hass, config_entry, gone)
