"""Sensors of the Kblue integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .climate import thermostat_unit
from .const import (
    CLIMATE_DEVICE_TYPES,
    DAYS,
    HEATING_LEVELS,
    PARAM_TEMPERATURE,
)
from .coordinator import KblueConfigEntry, KblueCoordinator, KblueDevice
from .entity import KblueDeviceEntity
from .thermostat import (
    active_program,
    day_index,
    format_time,
    parse_float,
    slot_at,
    week_schedule,
)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KblueConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of a config entry."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = []
    for device in coordinator.structure.devices.values():
        if device.device_type in CLIMATE_DEVICE_TYPES:
            entities.append(KblueTemperatureSensor(coordinator, device))
            entities.append(KblueScheduleSensor(coordinator, device))
    async_add_entities(entities)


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
        return thermostat_unit(self.values)

    @property
    def native_value(self) -> float | None:
        """Return the measured temperature."""
        return parse_float(self.values.get(PARAM_TEMPERATURE))


class KblueScheduleSensor(KblueDeviceEntity, SensorEntity):
    """The level the weekly program asks for now.

    It follows the program whatever the mode: in manual mode it shows what the
    program would ask for.
    """

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_translation_key = "scheduled_level"
    _attr_options = sorted(set(HEATING_LEVELS.values()))
    _unrecorded_attributes = frozenset({"program", "until", "schedule"})

    def __init__(self, coordinator: KblueCoordinator, device: KblueDevice) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, device)
        self._attr_unique_id = f"{device.serial}_scheduled_level"

    @property
    def native_value(self) -> str | None:
        """Return the level of the slot in use."""
        program = active_program(self.values)
        week = week_schedule(self.values, program) if program is not None else None
        if program is None or week is None:
            return None
        now = dt_util.now()
        return program.levels.get(slot_at(week[day_index(now)], now).level)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the program, the end of the slot and the whole week."""
        program = active_program(self.values)
        week = week_schedule(self.values, program) if program is not None else None
        if program is None or week is None:
            return None
        now = dt_util.now()
        return {
            "program": program.name,
            "until": format_time(slot_at(week[day_index(now)], now).until),
            "schedule": {
                DAYS[day]: [
                    {
                        "level": program.levels.get(slot.level, str(slot.level)),
                        "until": format_time(slot.until),
                    }
                    for slot in slots
                ]
                for day, slots in enumerate(week)
            },
        }
