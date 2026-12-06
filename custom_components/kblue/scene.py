"""Scenes of the Kblue integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.scene import Scene
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import KblueError
from .const import DOMAIN
from .coordinator import KblueConfigEntry, KblueCoordinator, KblueScene
from .entity import plant_device_info

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KblueConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the scenes of a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        KblueSceneEntity(coordinator, scene)
        for scene in coordinator.structure.scenes.values()
    )


class KblueSceneEntity(CoordinatorEntity[KblueCoordinator], Scene):
    """A scene configured in the official app."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: KblueCoordinator, scene: KblueScene) -> None:
        """Initialize the scene."""
        super().__init__(coordinator)
        self.scene = scene
        self._attr_unique_id = f"scene_{scene.id}"
        self._attr_name = scene.name
        self._attr_device_info = plant_device_info(coordinator, scene.plant_id)

    async def async_activate(self, **kwargs: Any) -> None:
        """Run the scene."""
        try:
            await self.coordinator.api.async_execute_scene(self.scene.id)
        except KblueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.coordinator.async_request_refresh()
