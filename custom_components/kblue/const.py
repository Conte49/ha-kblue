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
THERMOSTAT_TOPIC_SCHEDULE: Final = "03"
THERMOSTAT_TOPIC_HEATING: Final = "10"
THERMOSTAT_TOPIC_COOLING: Final = "11"

# Weekly schedule of the active program: one parameter per day, Sunday first.
DAY_PARAMS: Final = tuple(f"progDay{index}" for index in range(7))
DAYS: Final = (
    "sunday",
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
)
SCHEDULE_SLOTS: Final = 8
SCHEDULE_MIN_SLOT_MINUTES: Final = 15

# Levels of a schedule, by index, for heating and cooling programs.
LEVEL_ANTIFREEZE: Final = "antifreeze"
LEVEL_COMFORT: Final = "comfort"
LEVEL_COMFORT_PLUS: Final = "comfort_plus"
LEVEL_NIGHT: Final = "night"
LEVEL_ECONOMY: Final = "economy"
LEVEL_ECONOMY_PLUS: Final = "economy_plus"
HEATING_LEVELS: Final[dict[int, str]] = {
    0: LEVEL_ANTIFREEZE,
    1: LEVEL_COMFORT,
    2: LEVEL_NIGHT,
    3: LEVEL_ECONOMY,
    4: LEVEL_COMFORT_PLUS,
    5: LEVEL_ECONOMY_PLUS,
}
COOLING_LEVELS: Final[dict[int, str]] = {
    0: LEVEL_COMFORT,
    1: LEVEL_NIGHT,
    2: LEVEL_ECONOMY,
    3: LEVEL_COMFORT_PLUS,
}

# Temperature of each level. Each group is sent whole: topic 10 for heating,
# topic 11 for cooling, in the order the official app uses.
HEATING_LEVEL_PARAMS: Final[dict[str, str]] = {
    LEVEL_COMFORT: "heatingtempcomfort",
    LEVEL_COMFORT_PLUS: "heatingtempcomfortplus",
    LEVEL_ECONOMY: "heatingtempeconomy",
    LEVEL_NIGHT: "heatingtempnight",
    LEVEL_ANTIFREEZE: "tempantifreeze",
    LEVEL_ECONOMY_PLUS: "tempeconomyplus",
}
COOLING_LEVEL_PARAMS: Final[dict[str, str]] = {
    LEVEL_COMFORT: "coolingtempcomfort",
    LEVEL_COMFORT_PLUS: "coolingtempcomfortplus",
    LEVEL_ECONOMY: "coolingtempeconomy",
    LEVEL_NIGHT: "coolingtempnight",
}
HEATING_GROUP_INTS: Final = ("heatinggeoinhome", "heatinggeoouthome", "heatingtype")
COOLING_GROUP_INTS: Final = ("coolinggeoinhome", "coolinggeoouthome", "coolingtype")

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
        *DAY_PARAMS,
        *HEATING_LEVEL_PARAMS.values(),
        *COOLING_LEVEL_PARAMS.values(),
        *HEATING_GROUP_INTS,
        *COOLING_GROUP_INTS,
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
