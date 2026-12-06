"""Data update coordinator for the Kblue integration."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import KblueApi, KblueAuthenticationError, KblueError
from .const import (
    DOMAIN,
    LOGGER,
    PLANT_DEVICE_LISTS,
    POLLED_PARAMETERS,
    UPDATE_INTERVAL,
)

type KblueConfigEntry = ConfigEntry[KblueCoordinator]


@dataclass(frozen=True, slots=True)
class KbluePlant:
    """A plant (home) of the account."""

    id: str
    name: str


@dataclass(frozen=True, slots=True)
class KblueDevice:
    """A Kosmos device of a plant."""

    serial: str
    name: str
    device_type: str
    plant_id: str
    area: str | None


@dataclass(frozen=True, slots=True)
class KblueScene:
    """A scene of a plant."""

    id: str
    name: str
    plant_id: str


@dataclass(slots=True)
class KblueStructure:
    """Plants, devices and scenes, read once when the entry is set up."""

    plants: dict[str, KbluePlant] = field(default_factory=dict)
    devices: dict[str, KblueDevice] = field(default_factory=dict)
    scenes: dict[str, KblueScene] = field(default_factory=dict)


class KblueCoordinator(DataUpdateCoordinator[dict[str, dict[str, str]]]):
    """Poll the latest values of every supported device.

    The data maps each device serial to {parameter: value}.
    """

    config_entry: KblueConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: KblueConfigEntry, api: KblueApi
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.api = api
        self.structure = KblueStructure()
        # Device registry id of each plant, set before the platforms load.
        self.plant_device_ids: dict[str, str] = {}

    async def _async_setup(self) -> None:
        """Read the plants, their rooms, devices and scenes."""
        try:
            plants = await self.api.async_get_plants()
            trees = {
                plant["id"]: await self.api.async_get_plant_tree(plant["id"])
                for plant in plants
                if plant.get("id")
            }
        except KblueAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except KblueError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={"error": str(err)},
            ) from err
        self.structure = build_structure(plants, trees)

    async def _async_update_data(self) -> dict[str, dict[str, str]]:
        """Fetch the latest values, with one request per plant."""
        data: dict[str, dict[str, str]] = {}
        try:
            for plant_id in self.structure.plants:
                devices = [
                    device
                    for device in self.structure.devices.values()
                    if device.plant_id == plant_id
                ]
                if not devices:
                    continue
                parameters = sorted(
                    {
                        parameter
                        for device in devices
                        for parameter in POLLED_PARAMETERS[device.device_type]
                    }
                )
                data.update(
                    await self.api.async_get_measurements(
                        plant_id, [device.serial for device in devices], parameters
                    )
                )
        except KblueAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except KblueError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={"error": str(err)},
            ) from err
        return data

    def async_set_local_values(self, serial: str, values: dict[str, str]) -> None:
        """Apply values just sent to a device, before the next poll confirms them."""
        if self.data is None:
            return
        updated = dict(self.data)
        updated[serial] = {**updated.get(serial, {}), **values}
        self.async_set_updated_data(updated)


def build_structure(
    plants: list[dict[str, Any]], trees: dict[str, dict[str, Any]]
) -> KblueStructure:
    """Turn the cloud payloads into plants, supported devices and scenes."""
    structure = KblueStructure()
    for plant in plants:
        plant_id = plant.get("id")
        if not plant_id:
            continue
        structure.plants[plant_id] = KbluePlant(
            id=plant_id, name=plant.get("name") or plant_id
        )
        rooms = {
            room_id: room.get("name")
            for room_id, room in (
                (trees.get(plant_id) or {}).get("environments") or {}
            ).items()
        }
        for list_key, device_type in PLANT_DEVICE_LISTS.items():
            for device in plant.get(list_key) or []:
                serial = device.get("serial")
                if not serial:
                    continue
                reported_type = device.get("deviceType")
                structure.devices[serial] = KblueDevice(
                    serial=serial,
                    name=device.get("name") or serial,
                    device_type=(
                        reported_type
                        if reported_type in POLLED_PARAMETERS
                        else device_type
                    ),
                    plant_id=plant_id,
                    area=rooms.get(device.get("deviceEnvironmentId")),
                )
        for scene in plant.get("scenes") or []:
            scene_id = scene.get("id")
            if not scene_id:
                continue
            structure.scenes[scene_id] = KblueScene(
                id=scene_id, name=scene.get("name") or scene_id, plant_id=plant_id
            )
    return structure
