"""Thermostats (Kosmos probes) of the Kblue integration."""

from __future__ import annotations

from datetime import time
from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, PRECISION_TENTHS, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CLIMATE_DEVICE_TYPES,
    DAYS,
    DOMAIN,
    PARAM_MODE,
    PARAM_SCALE,
    PARAM_SETPOINT,
    PARAM_STATUS,
    PARAM_TEMPERATURE,
    PRESET_ANTIFREEZE,
    PRESET_AUTO,
    PRESET_MANUAL,
    PRESET_TEMPORARY_MANUAL,
    THERMOSTAT_MODE_AUTO,
    THERMOSTAT_MODE_MANUAL,
    THERMOSTAT_MODE_TEMPORARY_MANUAL,
    THERMOSTAT_STATUS_ANTIFREEZE,
    THERMOSTAT_STATUS_OFF,
    THERMOSTAT_STATUS_ON,
)
from .coordinator import KblueConfigEntry, KblueCoordinator, KblueDevice
from .entity import KblueDeviceEntity
from .thermostat import (
    active_program,
    async_send_schedule,
    async_send_settings,
    parse_float,
    parse_int,
)

PARALLEL_UPDATES = 1

MODE_TO_PRESET = {
    THERMOSTAT_MODE_MANUAL: PRESET_MANUAL,
    THERMOSTAT_MODE_AUTO: PRESET_AUTO,
    THERMOSTAT_MODE_TEMPORARY_MANUAL: PRESET_TEMPORARY_MANUAL,
}
PRESET_TO_MODE = {preset: mode for mode, preset in MODE_TO_PRESET.items()}

# Home Assistant 2026.11 renamed the temperature properties of climate
# entities to native_*; older versions still read the original names.
NATIVE_TEMPERATURE_API = hasattr(ClimateEntity, "native_temperature_unit")

# Setpoint limits, in the unit the thermostat uses.
LIMITS = {
    UnitOfTemperature.CELSIUS: (5.0, 35.0),
    UnitOfTemperature.FAHRENHEIT: (41.0, 95.0),
}


def thermostat_unit(values: dict[str, str]) -> UnitOfTemperature:
    """Return the unit a thermostat is set to."""
    return (
        UnitOfTemperature.FAHRENHEIT
        if values.get(PARAM_SCALE, "0") != "0"
        else UnitOfTemperature.CELSIUS
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KblueConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the thermostats of a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        KblueClimate(coordinator, device)
        for device in coordinator.structure.devices.values()
        if device.device_type in CLIMATE_DEVICE_TYPES
    )


class KblueClimate(KblueDeviceEntity, ClimateEntity):
    """A Kosmos thermostat.

    status: 0 off, 1 on, 2 antifreeze (heating only).
    mode: 0 manual, 1 automatic (weekly program), 2 temporary manual.
    The active program says whether it heats or cools.
    """

    _attr_name = None
    _attr_translation_key = "thermostat"
    _attr_precision = PRECISION_TENTHS
    _attr_target_temperature_step = 0.5
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, coordinator: KblueCoordinator, device: KblueDevice) -> None:
        """Initialize the thermostat."""
        super().__init__(coordinator, device)
        self._attr_unique_id = device.serial

    @property
    def _status(self) -> int | None:
        return parse_int(self.values.get(PARAM_STATUS))

    @property
    def _mode(self) -> int | None:
        return parse_int(self.values.get(PARAM_MODE))

    @property
    def _is_cooling_program(self) -> bool:
        """Return True when the active program is a cooling one."""
        program = active_program(self.values)
        return program is not None and program.cooling

    @property
    def _active_hvac_mode(self) -> HVACMode:
        return HVACMode.COOL if self._is_cooling_program else HVACMode.HEAT

    @property
    def native_temperature_unit(self) -> str:
        """Return the unit the thermostat is set to."""
        return thermostat_unit(self.values)

    @property
    def min_temp(self) -> float:
        """Return the lowest setpoint."""
        return LIMITS[thermostat_unit(self.values)][0]

    @property
    def max_temp(self) -> float:
        """Return the highest setpoint."""
        return LIMITS[thermostat_unit(self.values)][1]

    @property
    def native_current_temperature(self) -> float | None:
        """Return the measured temperature."""
        return parse_float(self.values.get(PARAM_TEMPERATURE))

    @property
    def native_target_temperature(self) -> float | None:
        """Return the setpoint in use."""
        return parse_float(self.values.get(PARAM_SETPOINT))

    if not NATIVE_TEMPERATURE_API:
        # Before Home Assistant 2026.11 only these names are read.
        temperature_unit = native_temperature_unit
        current_temperature = native_current_temperature
        target_temperature = native_target_temperature

    @property
    def hvac_modes(self) -> list[HVACMode]:
        """Return off and the mode of the active program."""
        return [HVACMode.OFF, self._active_hvac_mode]

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Return the current HVAC mode."""
        status = self._status
        if status is None:
            return None
        if status == THERMOSTAT_STATUS_OFF:
            return HVACMode.OFF
        return self._active_hvac_mode

    @property
    def preset_modes(self) -> list[str]:
        """Return the available presets."""
        presets = [PRESET_AUTO, PRESET_MANUAL, PRESET_TEMPORARY_MANUAL]
        if not self._is_cooling_program:
            presets.append(PRESET_ANTIFREEZE)
        return presets

    @property
    def preset_mode(self) -> str | None:
        """Return the current preset."""
        if self._status == THERMOSTAT_STATUS_ANTIFREEZE:
            return PRESET_ANTIFREEZE
        mode = self._mode
        return MODE_TO_PRESET.get(mode) if mode is not None else None

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Turn the thermostat off, or on with its active program."""
        await self._async_send(status=self._status_for(hvac_mode))

    async def async_turn_on(self) -> None:
        """Turn the thermostat on."""
        await self._async_send(status=THERMOSTAT_STATUS_ON)

    async def async_turn_off(self) -> None:
        """Turn the thermostat off."""
        await self._async_send(status=THERMOSTAT_STATUS_OFF)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the setpoint, as the official app does.

        A thermostat in automatic mode switches to temporary manual; in the
        other modes it keeps its mode.
        """
        status = self._status
        if (hvac_mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            status = self._status_for(hvac_mode)
        if status != THERMOSTAT_STATUS_ON:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="thermostat_not_on"
            )
        mode = self._mode
        if mode == THERMOSTAT_MODE_AUTO:
            mode = THERMOSTAT_MODE_TEMPORARY_MANUAL
        await self._async_send(
            status=status, mode=mode, setpoint=float(kwargs[ATTR_TEMPERATURE])
        )

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Change mode, or switch antifreeze on."""
        if preset_mode not in self.preset_modes:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_preset",
                translation_placeholders={"preset": preset_mode},
            )
        if preset_mode == PRESET_ANTIFREEZE:
            await self._async_send(status=THERMOSTAT_STATUS_ANTIFREEZE)
            return
        status = self._status
        if status == THERMOSTAT_STATUS_ANTIFREEZE:
            status = THERMOSTAT_STATUS_ON
        await self._async_send(status=status, mode=PRESET_TO_MODE[preset_mode])

    async def async_set_schedule(
        self, days: list[str], slots: list[dict[str, Any]]
    ) -> None:
        """Replace the given days of the active program with the same slots."""
        pairs: list[tuple[str, time]] = [
            (slot["level"], slot["until"]) for slot in slots
        ]
        await async_send_schedule(
            self.coordinator,
            self.device,
            {DAYS.index(day): pairs for day in days},
        )

    def _status_for(self, hvac_mode: HVACMode) -> int:
        """Return the status that matches an HVAC mode."""
        if hvac_mode == HVACMode.OFF:
            return THERMOSTAT_STATUS_OFF
        if hvac_mode == self._active_hvac_mode:
            return THERMOSTAT_STATUS_ON
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="hvac_mode_not_in_program",
            translation_placeholders={"hvac_mode": hvac_mode},
        )

    async def _async_send(
        self,
        *,
        status: int | None = None,
        mode: int | None = None,
        setpoint: float | None = None,
    ) -> None:
        """Send the settings group with the given changes."""
        await async_send_settings(
            self.coordinator, self.device, status=status, mode=mode, setpoint=setpoint
        )
