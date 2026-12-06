"""Program selection of the Kblue thermostats."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CLIMATE_DEVICE_TYPES, DOMAIN
from .coordinator import KblueConfigEntry, KblueCoordinator, KblueDevice
from .entity import KblueDeviceEntity
from .thermostat import Program, active_program, async_send_settings, programs

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KblueConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the program selectors of a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        KblueProgramSelect(coordinator, device)
        for device in coordinator.structure.devices.values()
        if device.device_type in CLIMATE_DEVICE_TYPES
    )


def program_labels(available: dict[int, Program]) -> dict[int, str]:
    """Return a unique label for each program: its name, numbered if repeated."""
    names = [program.name for program in available.values()]
    return {
        index: (
            program.name
            if names.count(program.name) == 1
            else f"{program.name} ({index + 1})"
        )
        for index, program in available.items()
    }


class KblueProgramSelect(KblueDeviceEntity, SelectEntity):
    """The program a thermostat follows in automatic mode."""

    _attr_translation_key = "program"

    def __init__(self, coordinator: KblueCoordinator, device: KblueDevice) -> None:
        """Initialize the selector."""
        super().__init__(coordinator, device)
        self._attr_unique_id = f"{device.serial}_program"

    @property
    def _labels(self) -> dict[int, str]:
        return program_labels(programs(self.values))

    @property
    def options(self) -> list[str]:
        """Return the programs of the thermostat."""
        return list(self._labels.values())

    @property
    def current_option(self) -> str | None:
        """Return the active program."""
        program = active_program(self.values)
        return self._labels.get(program.index) if program is not None else None

    async def async_select_option(self, option: str) -> None:
        """Make another program the active one."""
        for index, label in self._labels.items():
            if label == option:
                await async_send_settings(self.coordinator, self.device, program=index)
                return
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_program",
            translation_placeholders={"program": option},
        )
