"""Covers (shutters and blinds) of the Kblue integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.cover import (
    ATTR_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import KblueError
from .const import (
    COVER_DEVICE_TYPES,
    COVER_MOTION_CLOSING,
    COVER_MOTION_OPENING,
    COVER_TOPIC_POSITION,
    COVER_TOPIC_STOP,
    DEVICE_TYPE_BLIND,
    DOMAIN,
    PARAM_COVER_CURRENT,
    PARAM_COVER_MOTION,
    PARAM_COVER_STOP,
    PARAM_COVER_TARGET,
    PARAM_COVER_VALUE,
)
from .coordinator import KblueConfigEntry, KblueCoordinator, KblueDevice
from .entity import KblueDeviceEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KblueConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the covers of a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        KblueCover(coordinator, device)
        for device in coordinator.structure.devices.values()
        if device.device_type in COVER_DEVICE_TYPES
    )


class KblueCover(KblueDeviceEntity, CoverEntity):
    """A Kosmos shutter or blind. Position 100 is fully open, 0 is closed."""

    _attr_name = None
    _attr_supported_features = (
        CoverEntityFeature.OPEN
        | CoverEntityFeature.CLOSE
        | CoverEntityFeature.STOP
        | CoverEntityFeature.SET_POSITION
    )

    def __init__(self, coordinator: KblueCoordinator, device: KblueDevice) -> None:
        """Initialize the cover."""
        super().__init__(coordinator, device)
        self._attr_unique_id = device.serial
        self._attr_device_class = (
            CoverDeviceClass.BLIND
            if device.device_type == DEVICE_TYPE_BLIND
            else CoverDeviceClass.SHUTTER
        )

    @property
    def current_cover_position(self) -> int | None:
        """Return the position reported by the device."""
        for parameter in (PARAM_COVER_CURRENT, PARAM_COVER_VALUE, PARAM_COVER_TARGET):
            value = self.values.get(parameter)
            if value is None:
                continue
            try:
                return max(0, min(100, round(float(value))))
            except ValueError:
                continue
        return None

    @property
    def is_closed(self) -> bool | None:
        """Return True when the cover is fully closed."""
        position = self.current_cover_position
        return None if position is None else position == 0

    @property
    def is_opening(self) -> bool:
        """Return True while the cover is opening."""
        return self.values.get(PARAM_COVER_MOTION) == COVER_MOTION_OPENING

    @property
    def is_closing(self) -> bool:
        """Return True while the cover is closing."""
        return self.values.get(PARAM_COVER_MOTION) == COVER_MOTION_CLOSING

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open the cover."""
        await self._async_move(100)

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close the cover."""
        await self._async_move(0)

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Move the cover to a position."""
        await self._async_move(int(kwargs[ATTR_POSITION]))

    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop the cover."""
        await self._async_send(COVER_TOPIC_STOP, {PARAM_COVER_STOP: "1"})
        await self.coordinator.async_request_refresh()

    async def _async_move(self, position: int) -> None:
        """Send a target position; the next polls report the real one."""
        await self._async_send(
            COVER_TOPIC_POSITION, {PARAM_COVER_TARGET: str(position)}
        )
        await self.coordinator.async_request_refresh()

    async def _async_send(self, topic: str, values: dict[str, str]) -> None:
        """Send a command, turning API errors into Home Assistant errors."""
        try:
            await self.coordinator.api.async_send_device_command(
                self.device.serial, self.device.device_type, topic, values
            )
        except KblueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
