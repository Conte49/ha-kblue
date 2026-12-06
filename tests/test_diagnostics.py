"""Tests for the Kblue diagnostics."""

from __future__ import annotations

import json

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.kblue.diagnostics import async_get_config_entry_diagnostics

from . import setup_integration
from .conftest import BLIND, PASSWORD, PLANT_ID, PROBE, SCENE_ID, SHUTTER, USERNAME


async def test_diagnostics_hide_private_data(
    hass: HomeAssistant,
    mock_cloud: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Credentials, identifiers and names never appear in diagnostics."""
    await setup_integration(hass, config_entry)
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    dump = json.dumps(diagnostics)

    for private in (
        USERNAME,
        PASSWORD,
        PLANT_ID,
        PROBE,
        SHUTTER,
        BLIND,
        SCENE_ID,
        "Living room",
        "Kitchen blind",
        "Home",
    ):
        assert private not in dump

    assert diagnostics["plants"] == 1
    assert diagnostics["scenes_per_plant"] == {"plant_1": 1}
    assert {device["device_type"] for device in diagnostics["devices"]} == {
        "PROBE",
        "SHUTTER",
        "BLIND",
    }
    probe = next(d for d in diagnostics["devices"] if d["device_type"] == "PROBE")
    assert probe["values"]["currentsetpoint"] == "19.5"
