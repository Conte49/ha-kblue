"""Sensors of the Kblue integration."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .climate import parse_float
from .const import CLIMATE_DEVICE_TYPES, PARAM_SCALE, PARAM_TEMPERATURE
from .coordinator import KblueConfigEntry, KblueCoordinator, KblueDevice
from .entity import KblueDeviceEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KblueConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        KblueTemperatureSensor(coordinator, device)
        for device in coordinator.structure.devices.values()
        if device.device_type in CLIMATE_DEVICE_TYPES
    )


class KblueTemperatureSensor(KblueDeviceEntity, SensorEntity):
    """Temperature measured by a Kosmos thermostat."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator: KblueCoordinator, device: KblueDevice) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, device)
        self._attr_unique_id = f"{device.serial}_temperature"

    @property
    def native_unit_of_measurement(self) -> str:
        """Return the unit the thermostat is set to."""
        return (
            UnitOfTemperature.FAHRENHEIT
            if self.values.get(PARAM_SCALE, "0") != "0"
            else UnitOfTemperature.CELSIUS
        )

    @property
    def native_value(self) -> float | None:
        """Return the measured temperature."""
        return parse_float(self.values.get(PARAM_TEMPERATURE))
