"""Temperatures of the schedule levels of the Kblue thermostats."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .climate import thermostat_unit
from .const import CLIMATE_DEVICE_TYPES, COOLING_LEVEL_PARAMS, HEATING_LEVEL_PARAMS
from .coordinator import KblueConfigEntry, KblueCoordinator, KblueDevice
from .entity import KblueDeviceEntity
from .thermostat import async_send_level_temperature, parse_float

PARALLEL_UPDATES = 1

# Range and step of the official app, in the unit the thermostat uses.
LIMITS = {
    UnitOfTemperature.CELSIUS: (0.0, 34.5),
    UnitOfTemperature.FAHRENHEIT: (32.0, 94.5),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KblueConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the level temperatures of a config entry."""
    coordinator = entry.runtime_data
    entities: list[KblueLevelTemperature] = []
    for device in coordinator.structure.devices.values():
        if device.device_type not in CLIMATE_DEVICE_TYPES:
            continue
        entities.extend(
            KblueLevelTemperature(coordinator, device, cooling=False, level=level)
            for level in HEATING_LEVEL_PARAMS
        )
        entities.extend(
            KblueLevelTemperature(coordinator, device, cooling=True, level=level)
            for level in COOLING_LEVEL_PARAMS
        )
    async_add_entities(entities)


class KblueLevelTemperature(KblueDeviceEntity, NumberEntity):
    """The temperature a schedule level stands for."""

    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_step = 0.5

    def __init__(
        self,
        coordinator: KblueCoordinator,
        device: KblueDevice,
        *,
        cooling: bool,
        level: str,
    ) -> None:
        """Initialize the level temperature."""
        super().__init__(coordinator, device)
        self._cooling = cooling
        self._level = level
        self._param = (COOLING_LEVEL_PARAMS if cooling else HEATING_LEVEL_PARAMS)[level]
        prefix = "cooling" if cooling else "heating"
        self._attr_translation_key = f"{prefix}_{level}"
        self._attr_unique_id = f"{device.serial}_{prefix}_{level}"
        # Cooling is rare with Kosmos thermostats: those entities start disabled.
        self._attr_entity_registry_enabled_default = not cooling

    @property
    def native_unit_of_measurement(self) -> str:
        """Return the unit the thermostat is set to."""
        return thermostat_unit(self.values)

    @property
    def native_min_value(self) -> float:
        """Return the lowest temperature of a level."""
        return LIMITS[thermostat_unit(self.values)][0]

    @property
    def native_max_value(self) -> float:
        """Return the highest temperature of a level."""
        return LIMITS[thermostat_unit(self.values)][1]

    @property
    def native_value(self) -> float | None:
        """Return the temperature of the level."""
        return parse_float(self.values.get(self._param))

    async def async_set_native_value(self, value: float) -> None:
        """Change the temperature of the level, in steps of 0.5 like the app."""
        await async_send_level_temperature(
            self.coordinator,
            self.device,
            cooling=self._cooling,
            level=self._level,
            temperature=round(value * 2) / 2,
        )
