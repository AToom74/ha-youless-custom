"""async_setup_entry: unreachable device and rejected password."""

from unittest.mock import MagicMock, patch

import requests
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.youless_custom.const import DOMAIN
from tests.test_coordinator import _EmptyCacheDevice


def _entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="aa:bb:cc:dd:ee:ff",
        data={"host": "1.1.1.1", "name": "YouLess", "username": "", "password": "pw"},
    )
    entry.add_to_hass(hass)
    return entry


async def test_unreachable_device_retries_setup(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    device = MagicMock()
    device.initialize.side_effect = requests.exceptions.ConnectionError("down")
    with patch("custom_components.youless_custom.build_device", return_value=device):
        await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_rejected_password_starts_reauth(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with patch(
        "custom_components.youless_custom.build_device",
        return_value=_EmptyCacheDevice(),
    ), patch(
        "custom_components.youless_custom.coordinator.is_unauthorized",
        return_value=True,
    ):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [f["context"]["source"] for f in flows] == ["reauth"]

