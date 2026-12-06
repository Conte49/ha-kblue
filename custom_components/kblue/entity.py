"""Base entity for the Kblue integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DEVICE_TYPE_BLIND,
    DEVICE_TYPE_PROBE,
    DEVICE_TYPE_SHUTTER,
    DOMAIN,
    MANUFACTURER,
)
from .coordinator import KblueCoordinator, KblueDevice

MODELS = {
    DEVICE_TYPE_PROBE: "Kosmos thermostat",
    DEVICE_TYPE_SHUTTER: "Kosmos shutter",
    DEVICE_TYPE_BLIND: "Kosmos blind",
}


def plant_device_info(coordinator: KblueCoordinator, plant_id: str) -> DeviceInfo:
    """Return the device info of a plant, which groups its scenes."""
    plant = coordinator.structure.plants[plant_id]
    return DeviceInfo(
        identifiers={(DOMAIN, plant.id)},
        name=plant.name,
        manufacturer=MANUFACTURER,
        model="Plant",
    )


class KblueDeviceEntity(CoordinatorEntity[KblueCoordinator]):
    """An entity bound to one Kosmos device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: KblueCoordinator, device: KblueDevice) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.device = device
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device.serial)},
            name=device.name,
            manufacturer=MANUFACTURER,
            model=MODELS.get(device.device_type, "Kosmos"),
            suggested_area=device.area,
            via_device_id=coordinator.plant_device_ids[device.plant_id],
        )

    @property
    def values(self) -> dict[str, str]:
        """Return the latest values of the device."""
        return (self.coordinator.data or {}).get(self.device.serial, {})

    @property
    def available(self) -> bool:
        """Return True when the device has reported values."""
        return super().available and bool(self.values)
