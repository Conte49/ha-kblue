"""Thermostats (Kosmos probes) of the Kblue integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, PRECISION_TENTHS, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import KblueError
from .const import (
    CLIMATE_DEVICE_TYPES,
    DOMAIN,
    PARAM_FANCOIL,
    PARAM_MODE,
    PARAM_PROGRAM,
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

PARALLEL_UPDATES = 1

MODE_TO_PRESET = {
    THERMOSTAT_MODE_MANUAL: PRESET_MANUAL,
    THERMOSTAT_MODE_AUTO: PRESET_AUTO,
    THERMOSTAT_MODE_TEMPORARY_MANUAL: PRESET_TEMPORARY_MANUAL,
}
PRESET_TO_MODE = {preset: mode for mode, preset in MODE_TO_PRESET.items()}

# Setpoint limits, in the unit the thermostat uses.
LIMITS = {
    UnitOfTemperature.CELSIUS: (5.0, 35.0),
    UnitOfTemperature.FAHRENHEIT: (41.0, 95.0),
}


def parse_int(value: str | None) -> int | None:
    """Parse an integer the cloud may send as "1" or "1.0"."""
    if value is None:
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def parse_float(value: str | None) -> float | None:
    """Parse a decimal number."""
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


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
    The active program (prog0..prog5) says whether it heats or cools.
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
        program = parse_int(self.values.get(PARAM_PROGRAM))
        definition = self.values.get(f"prog{program}") if program is not None else None
        fields = definition.split(";") if definition else []
        return len(fields) > 2 and fields[2] != "0"

    @property
    def _active_hvac_mode(self) -> HVACMode:
        return HVACMode.COOL if self._is_cooling_program else HVACMode.HEAT

    @property
    def temperature_unit(self) -> str:
        """Return the unit the thermostat is set to."""
        return (
            UnitOfTemperature.FAHRENHEIT
            if self.values.get(PARAM_SCALE, "0") != "0"
            else UnitOfTemperature.CELSIUS
        )

    @property
    def min_temp(self) -> float:
        """Return the lowest setpoint."""
        return LIMITS[self.temperature_unit][0]

    @property
    def max_temp(self) -> float:
        """Return the highest setpoint."""
        return LIMITS[self.temperature_unit][1]

    @property
    def current_temperature(self) -> float | None:
        """Return the measured temperature."""
        return parse_float(self.values.get(PARAM_TEMPERATURE))

    @property
    def target_temperature(self) -> float | None:
        """Return the setpoint in use."""
        return parse_float(self.values.get(PARAM_SETPOINT))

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
        """Send the whole settings group, changing only the given fields."""
        current_status = self._status
        current_mode = self._mode
        program = parse_int(self.values.get(PARAM_PROGRAM))
        current_setpoint = self.target_temperature
        fancoil = self.values.get(PARAM_FANCOIL)
        if (
            current_status is None
            or current_mode is None
            or program is None
            or current_setpoint is None
            or fancoil is None
        ):
            # Never send a partial group: the thermostat would take the gaps
            # as new values.
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="state_unknown"
            )
        new_status = current_status if status is None else status
        new_mode = current_mode if mode is None else mode
        new_setpoint = current_setpoint if setpoint is None else round(setpoint, 1)
        try:
            await self.coordinator.api.async_send_thermostat_settings(
                self.device.plant_id,
                self.device.serial,
                status=new_status,
                mode=new_mode,
                program=program,
                setpoint=new_setpoint,
                fancoil=fancoil,
            )
        except KblueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        self.coordinator.async_set_local_values(
            self.device.serial,
            {
                PARAM_STATUS: str(new_status),
                PARAM_MODE: str(new_mode),
                PARAM_SETPOINT: str(new_setpoint),
            },
        )
