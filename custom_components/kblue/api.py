"""Client for the Kblue cloud API used by the Kblue MyHub app."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
from http import HTTPStatus
import json
from typing import Any

import aiohttp

from .const import API_BASE_URL, API_TIMEOUT, LOGGER, THERMOSTAT_TOPIC_SETTINGS


class KblueError(Exception):
    """Base error for the Kblue API."""


class KblueConnectionError(KblueError):
    """The cloud could not be reached or answered with a server error."""


class KblueAuthenticationError(KblueError):
    """The credentials were rejected."""


class KbluePrivacyNotAcceptedError(KblueAuthenticationError):
    """The account has not accepted the privacy policy in the official app."""


class KblueApiError(KblueError):
    """The cloud rejected a request."""

    def __init__(self, status: int, message: str) -> None:
        """Store the HTTP status of the rejected request."""
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


def measurement_value(measurement: Mapping[str, Any]) -> str | None:
    """Return the value of a measurement as a string.

    The cloud fills one or more of stringVal, doubleVal and intVal; stringVal is
    the most faithful, so it wins. A missing value stays None.
    """
    for key in ("stringVal", "doubleVal", "intVal"):
        value = measurement.get(key)
        if value is not None:
            return str(value)
    return None


def format_setpoint(value: float) -> str:
    """Format a temperature as the cloud expects it, e.g. +19.5 or +05.0."""
    return f"+{value:04.1f}"


class KblueApi:
    """Minimal async client for the endpoints this integration needs."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        username: str,
        password: str,
        base_url: str = API_BASE_URL,
    ) -> None:
        """Initialize the client."""
        self._session = session
        self._username = username
        self._password = password
        self._base_url = base_url
        self._token: str | None = None
        self._login_lock = asyncio.Lock()

    async def async_login(self) -> None:
        """Log in and keep the session token in memory."""
        async with self._login_lock:
            await self._async_login_locked()

    async def _async_ensure_token(self, stale_token: str | None) -> None:
        """Log in, unless another request already replaced the stale token."""
        async with self._login_lock:
            if self._token is not None and self._token != stale_token:
                return
            await self._async_login_locked()

    async def _async_login_locked(self) -> None:
        """Log in; the caller holds the login lock."""
        data = await self._raw_request(
            "POST",
            "auth/v2",
            {"username": self._username, "password": self._password},
            authenticated=False,
        )
        if not isinstance(data, dict) or not data.get("token"):
            raise KblueApiError(HTTPStatus.OK, "login response without token")
        if data.get("privacyAccepted") is False:
            raise KbluePrivacyNotAcceptedError(
                "privacy policy not accepted in the official app"
            )
        self._token = data["token"]

    async def async_get_plants(self) -> list[dict[str, Any]]:
        """Return the plants of the account, with their devices and scenes."""
        data = await self._request("GET", "plants")
        return list(data.get("data") or []) if isinstance(data, dict) else []

    async def async_get_plant_tree(self, plant_id: str) -> dict[str, Any]:
        """Return the rooms of a plant and the devices assigned to them."""
        data = await self._request("GET", f"v2/plants/{plant_id}/tree")
        return dict(data.get("data") or {}) if isinstance(data, dict) else {}

    async def async_get_measurements(
        self,
        plant_id: str,
        serials: Iterable[str],
        parameters: Iterable[str],
    ) -> dict[str, dict[str, str]]:
        """Return the latest values of the given parameters for many devices.

        The result maps each serial to {parameter: value}. Parameters a device
        never reported are absent.
        """
        data = await self._request(
            "POST",
            f"v2/devices/{plant_id}/resourceidslasts/parameters",
            {"resourceIds": list(serials), "parameters": list(parameters)},
        )
        result: dict[str, dict[str, str]] = {}
        if not isinstance(data, dict):
            return result
        for serial, measurements in (data.get("devicesMeasurements") or {}).items():
            values: dict[str, str] = {}
            for measurement in measurements or []:
                parameter = measurement.get("parameter")
                value = measurement_value(measurement)
                if parameter and value is not None:
                    values[parameter] = value
            result[serial] = values
        return result

    async def async_send_device_command(
        self,
        serial: str,
        device_type: str,
        topic: str,
        values: Mapping[str, str],
    ) -> None:
        """Send a command to a Kosmos device (covers)."""
        await self._request(
            "POST",
            f"v2/devices/{serial}/sendCommand/{topic}",
            {"deviceType": device_type, "parValues": dict(values)},
        )

    async def async_send_thermostat_settings(
        self,
        plant_id: str,
        serial: str,
        *,
        status: int,
        mode: int,
        program: int,
        setpoint: float,
        fancoil: str,
    ) -> None:
        """Send the full settings group (topic 02) to a thermostat.

        The five fields always travel together: send the current value of the
        ones that do not change.
        """
        await self.async_send_thermostat_command(
            plant_id,
            serial,
            THERMOSTAT_TOPIC_SETTINGS,
            {
                "status": status,
                "mode": mode,
                "program": program,
                "currentsetpoint": format_setpoint(setpoint),
                "fancoil": fancoil,
            },
        )

    async def async_send_thermostat_command(
        self, plant_id: str, serial: str, topic: str, payload: Mapping[str, Any]
    ) -> None:
        """Send a command topic to a thermostat."""
        await self._request(
            "POST",
            f"thermostats/{plant_id}/{serial}/sendCommand/{topic}",
            dict(payload),
        )

    async def async_execute_scene(self, scene_id: str) -> None:
        """Run a scene of a plant."""
        await self._request("POST", f"v2/scenes/execute/{scene_id}")

    async def _request(self, method: str, path: str, payload: Any | None = None) -> Any:
        """Make an authenticated request, logging in again once if needed.

        A 401 means the cloud refused the request before acting on it, so
        repeating it once with a new token cannot run a command twice.
        """
        if self._token is None:
            await self._async_ensure_token(None)
        token = self._token
        try:
            return await self._raw_request(method, path, payload)
        except KblueAuthenticationError:
            LOGGER.debug("Session expired, logging in again")
            await self._async_ensure_token(token)
            return await self._raw_request(method, path, payload)

    async def _raw_request(
        self,
        method: str,
        path: str,
        payload: Any | None = None,
        authenticated: bool = True,
    ) -> Any:
        """Make a request and decode the JSON answer."""
        headers = {"Accept": "application/json"}
        if authenticated and self._token:
            headers["X-Auth-Token"] = self._token
        try:
            async with self._session.request(
                method,
                self._base_url + path,
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=API_TIMEOUT),
                allow_redirects=False,
            ) as response:
                if response.status == HTTPStatus.UNAUTHORIZED:
                    raise KblueAuthenticationError(
                        f"HTTP {response.status} on {method} {path.split('/')[0]}"
                    )
                if response.status >= HTTPStatus.INTERNAL_SERVER_ERROR:
                    raise KblueConnectionError(f"HTTP {response.status}")
                if response.status >= HTTPStatus.BAD_REQUEST:
                    raise KblueApiError(response.status, (await response.text())[:200])
                if response.status != HTTPStatus.OK:
                    raise KblueApiError(response.status, "unexpected status")
                text = await response.text()
        except (TimeoutError, aiohttp.ClientError) as err:
            raise KblueConnectionError(str(err) or type(err).__name__) from err
        if not text.strip():
            return None
        try:
            return json.loads(text)
        except ValueError as err:
            raise KblueApiError(HTTPStatus.OK, "invalid JSON in response") from err
