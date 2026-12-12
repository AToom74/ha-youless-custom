"""DataUpdateCoordinator for the YouLess (custom) integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Mapping

import requests
from youless_api import YoulessAPI

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LOGGER,
)

# Typed config entry so the coordinator is available via entry.runtime_data
type YoulessConfigEntry = ConfigEntry[YoulessCoordinator]


def build_device(data: Mapping[str, Any]) -> YoulessAPI:
    """Create a YoulessAPI client from config entry data.

    The youless_api library only sends HTTP Basic auth when the ``username``
    argument is not ``None`` - passing ``None`` disables auth entirely, even
    if a password was given. A YouLess LS120 only has a password field (no
    username) in its web UI, so when a password is set we still need to pass
    a (possibly empty) username, otherwise the password is silently ignored.
    """
    password = data.get(CONF_PASSWORD) or None
    username = (data.get(CONF_USERNAME) or "") if password else None
    return YoulessAPI(data[CONF_HOST], username, password)


# Data endpoints in the order youless_api tries them: LS120 (/e), then LS110 (/a).
_AUTH_PROBE_PATHS = ("/e", "/a?f=j")


def is_unauthorized(data: Mapping[str, Any]) -> bool:
    """Return True if the device refuses the configured credentials.

    A password-protected YouLess answers its data endpoints with 403 (or 401)
    but keeps ``/d`` open, and youless_api swallows these errors: a wrong
    password makes ``initialize`` assume a model and leaves the data cache
    empty. So the data endpoint is requested directly. Blocking: run it in the
    executor. An unreachable device is not an authentication failure.
    """
    password = data.get(CONF_PASSWORD) or None
    auth = ((data.get(CONF_USERNAME) or ""), password) if password else None
    for path in _AUTH_PROBE_PATHS:
        try:
            response = requests.get(
                f"http://{data[CONF_HOST]}{path}", auth=auth, timeout=5
            )
        except requests.exceptions.RequestException:
            return False
        if response.status_code in (401, 403):
            return True
        if response.status_code < 400:
            return False
        # 404 etc.: this model has no such endpoint, try the next one.
    return False


class YoulessCoordinator(DataUpdateCoordinator[None]):
    """Fetch data from the YouLess device on a configurable interval."""

    config_entry: YoulessConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: YoulessConfigEntry,
        device: YoulessAPI,
    ) -> None:
        """Initialize the coordinator."""
        self.device = device

        # Poll interval comes from the options first, then the initial data,
        # then falls back to the default. Changing it in the options and
        # reloading the entry is what makes it take effect (see __init__.py).
        interval_seconds = entry.options.get(
            CONF_SCAN_INTERVAL,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )

        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=interval_seconds),
        )

    async def _async_update_data(self) -> None:
        """Refresh the device data in the executor (the library is blocking)."""
        try:
            await self.hass.async_add_executor_job(self.device.update)
        except requests.exceptions.RequestException as err:
            raise UpdateFailed(f"Error communicating with YouLess: {err}") from err

        # The library swallows HTTP 401/errors and leaves its cache empty; the
        # property then raises TypeError instead of returning None.
        try:
            usage = self.device.current_power_usage
        except TypeError:
            usage = None
        if usage is not None:
            return

        if await self.hass.async_add_executor_job(
            is_unauthorized, self.config_entry.data
        ):
            raise ConfigEntryAuthFailed("YouLess rejected the password")
        raise UpdateFailed("No data received from YouLess")
