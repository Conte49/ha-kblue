"""Diagnostics for the Kblue integration."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import KblueConfigEntry

REDACTED = "**REDACTED**"


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: KblueConfigEntry
) -> dict[str, Any]:
    """Return diagnostics without credentials, identifiers or names.

    Plants, devices and scenes are numbered instead of showing their cloud ids,
    serials and the names given in the app.
    """
    coordinator = entry.runtime_data
    structure = coordinator.structure

    plant_alias = {
        plant_id: f"plant_{index}"
        for index, plant_id in enumerate(structure.plants, start=1)
    }
    device_alias = {
        serial: f"device_{index}"
        for index, serial in enumerate(structure.devices, start=1)
    }

    devices = []
    for serial, device in structure.devices.items():
        info = asdict(device)
        info.update(
            serial=device_alias[serial],
            plant_id=plant_alias.get(device.plant_id, REDACTED),
            name=REDACTED,
            area=REDACTED if device.area else None,
            values=(coordinator.data or {}).get(serial, {}),
        )
        devices.append(info)

    return {
        "entry": {"title": REDACTED, "data": {key: REDACTED for key in entry.data}},
        "last_update_success": coordinator.last_update_success,
        "plants": len(structure.plants),
        "scenes_per_plant": {
            alias: sum(
                1 for scene in structure.scenes.values() if scene.plant_id == plant_id
            )
            for plant_id, alias in plant_alias.items()
        },
        "devices": devices,
    }
