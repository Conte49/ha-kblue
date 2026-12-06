"""Constants for the Kblue integration."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Final

DOMAIN: Final = "kblue"
LOGGER = logging.getLogger(__package__)

MANUFACTURER: Final = "Kblue"

API_BASE_URL: Final = "https://services.kblue.cloud/app/"
API_TIMEOUT: Final = 30

UPDATE_INTERVAL: Final = timedelta(seconds=30)

# Device types reported by the cloud.
DEVICE_TYPE_PROBE: Final = "PROBE"
DEVICE_TYPE_SHUTTER: Final = "SHUTTER"
DEVICE_TYPE_BLIND: Final = "BLIND"

# Keys of the plant payload that list devices, with the device type they hold.
PLANT_DEVICE_LISTS: Final[dict[str, str]] = {
    "probes": DEVICE_TYPE_PROBE,
    "shutters": DEVICE_TYPE_SHUTTER,
    "blinds": DEVICE_TYPE_BLIND,
}

COVER_DEVICE_TYPES: Final = (DEVICE_TYPE_SHUTTER, DEVICE_TYPE_BLIND)
CLIMATE_DEVICE_TYPES: Final = (DEVICE_TYPE_PROBE,)

# Cover parameters.
PARAM_COVER_CURRENT: Final = "currentValue"
PARAM_COVER_VALUE: Final = "value"
PARAM_COVER_TARGET: Final = "targetValue"
PARAM_COVER_MOTION: Final = "statoTapparella"
PARAM_COVER_STOP: Final = "stop"

COVER_MOTION_STOPPED: Final = "0"
COVER_MOTION_OPENING: Final = "1"
COVER_MOTION_CLOSING: Final = "2"

COVER_TOPIC_POSITION: Final = "12"
COVER_TOPIC_STOP: Final = "13"

# Thermostat parameters.
PARAM_TEMPERATURE: Final = "temperature"
PARAM_SETPOINT: Final = "currentsetpoint"
PARAM_MODE: Final = "mode"
PARAM_PROGRAM: Final = "program"
PARAM_STATUS: Final = "status"
PARAM_SCALE: Final = "scale"
PARAM_FANCOIL: Final = "fancoil"
PROGRAM_PARAMS: Final = tuple(f"prog{index}" for index in range(6))

THERMOSTAT_TOPIC_SETTINGS: Final = "02"

THERMOSTAT_STATUS_OFF: Final = 0
THERMOSTAT_STATUS_ON: Final = 1
THERMOSTAT_STATUS_ANTIFREEZE: Final = 2

THERMOSTAT_MODE_MANUAL: Final = 0
THERMOSTAT_MODE_AUTO: Final = 1
THERMOSTAT_MODE_TEMPORARY_MANUAL: Final = 2

PRESET_AUTO: Final = "auto"
PRESET_MANUAL: Final = "manual"
PRESET_TEMPORARY_MANUAL: Final = "temporary_manual"
PRESET_ANTIFREEZE: Final = "antifreeze"

POLLED_PARAMETERS: Final[dict[str, tuple[str, ...]]] = {
    DEVICE_TYPE_PROBE: (
        PARAM_TEMPERATURE,
        PARAM_SETPOINT,
        PARAM_MODE,
        PARAM_PROGRAM,
        PARAM_STATUS,
        PARAM_SCALE,
        PARAM_FANCOIL,
        *PROGRAM_PARAMS,
    ),
    DEVICE_TYPE_SHUTTER: (
        PARAM_COVER_CURRENT,
        PARAM_COVER_VALUE,
        PARAM_COVER_TARGET,
        PARAM_COVER_MOTION,
    ),
    DEVICE_TYPE_BLIND: (
        PARAM_COVER_CURRENT,
        PARAM_COVER_VALUE,
        PARAM_COVER_TARGET,
        PARAM_COVER_MOTION,
    ),
}
