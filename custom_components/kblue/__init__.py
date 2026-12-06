"""The Kblue integration: Kosmos shutters, thermostats and scenes via the Kblue cloud."""

from __future__ import annotations

from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    config_validation as cv,
)
from homeassistant.helpers import (
    device_registry as dr,
)
from homeassistant.helpers import (
    service,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
import voluptuous as vol

from .api import KblueApi
from .const import DAYS, DOMAIN, SCHEDULE_SLOTS
from .coordinator import KblueConfigEntry, KblueCoordinator
from .entity import plant_device_info

PLATFORMS: list[Platform] = [
    Platform.CLIMATE,
    Platform.COVER,
    Platform.NUMBER,
    Platform.SCENE,
    Platform.SELECT,
    Platform.SENSOR,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_SET_SCHEDULE = "set_schedule"
SET_SCHEDULE_SCHEMA = {
    vol.Required("days"): vol.All(
        cv.ensure_list,
        [vol.In(DAYS)],
        vol.Length(min=1),
        lambda days: list(dict.fromkeys(days)),
    ),
    vol.Required("slots"): vol.All(
        cv.ensure_list,
        vol.Length(min=1, max=SCHEDULE_SLOTS),
        [
            vol.Schema(
                {
                    vol.Required("level"): cv.string,
                    vol.Required("until"): cv.time,
                }
            )
        ],
    ),
}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions of the integration."""
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SET_SCHEDULE,
        entity_domain=CLIMATE_DOMAIN,
        schema=SET_SCHEDULE_SCHEMA,
        func="async_set_schedule",
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: KblueConfigEntry) -> bool:
    """Set up Kblue from a config entry."""
    api = KblueApi(
        async_get_clientsession(hass),
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    coordinator = KblueCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()

    # Plants are the parents of their devices: register them first.
    device_registry = dr.async_get(hass)
    for plant_id in coordinator.structure.plants:
        plant_device = device_registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            **plant_device_info(coordinator, plant_id),
        )
        coordinator.plant_device_ids[plant_id] = plant_device.id

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KblueConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: KblueConfigEntry, device_entry: dr.DeviceEntry
) -> bool:
    """Allow removing a device only when the cloud no longer lists it."""
    structure = entry.runtime_data.structure
    return not any(
        identifier in structure.devices or identifier in structure.plants
        for domain, identifier in device_entry.identifiers
        if domain == DOMAIN
    )
