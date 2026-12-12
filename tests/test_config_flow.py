"""Config flow: setup and reconfigure."""

from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import requests

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.youless_custom.const import DOMAIN

MAC = "aa:bb:cc:dd:ee:ff"


def _device(mac=MAC, error=None):
    device = MagicMock(mac_address=mac)
    device.initialize.side_effect = error
    return device


@contextmanager
def _patch_device(unauthorized=False, **kwargs):
    with patch(
        "custom_components.youless_custom.config_flow.build_device",
        return_value=_device(**kwargs),
    ), patch(
        "custom_components.youless_custom.config_flow.is_unauthorized",
        return_value=unauthorized,
    ):
        yield


def _entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MAC,
        data={"host": "1.1.1.1", "name": "YouLess", "username": "", "password": ""},
        options={"scan_interval": 10},
    )
    entry.add_to_hass(hass)
    return entry


async def test_user_flow_creates_entry(hass: HomeAssistant) -> None:
    # Creating the entry makes HA set it up; stub that so no device is contacted.
    with _patch_device(), patch(
        "custom_components.youless_custom.async_setup_entry", return_value=True
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": "1.2.3.4", "scan_interval": 30}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["host"] == "1.2.3.4"
    assert result["options"] == {"scan_interval": 30}


async def test_user_flow_cannot_connect(hass: HomeAssistant) -> None:
    with _patch_device(error=requests.exceptions.ConnectionError("boom")):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": "1.2.3.4", "scan_interval": 10}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_reconfigure_updates_host(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with _patch_device():
        result = await entry.start_reconfigure_flow(hass)
        assert result["type"] is FlowResultType.FORM
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": "2.2.2.2", "username": "", "password": ""}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["host"] == "2.2.2.2"
    assert entry.data["name"] == "YouLess"  # untouched
    assert entry.options == {"scan_interval": 10}  # untouched


async def test_reconfigure_cannot_connect_keeps_entry(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with _patch_device(error=requests.exceptions.ConnectionError("boom")):
        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": "2.2.2.2", "username": "", "password": ""}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert entry.data["host"] == "1.1.1.1"


async def test_reconfigure_rejects_a_different_device(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with _patch_device(mac="11:22:33:44:55:66"):
        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": "2.2.2.2", "username": "", "password": ""}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"
    assert entry.data["host"] == "1.1.1.1"


async def test_user_flow_wrong_password(hass: HomeAssistant) -> None:
    with _patch_device(unauthorized=True):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": "1.2.3.4", "password": "bad"}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_reauth_updates_password(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with _patch_device(), patch(
        "custom_components.youless_custom.async_setup_entry", return_value=True
    ):
        result = await entry.start_reauth_flow(hass)
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "reauth_confirm"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"username": "", "password": "new"}
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["password"] == "new"
    assert entry.data["host"] == "1.1.1.1"  # untouched


async def test_reauth_wrong_password_keeps_entry(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with _patch_device(unauthorized=True):
        result = await entry.start_reauth_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"username": "", "password": "bad"}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
    assert entry.data["password"] == ""


async def test_reauth_rejects_a_different_device(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    with _patch_device(mac="11:22:33:44:55:66"):
        result = await entry.start_reauth_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"username": "", "password": "new"}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"
    assert entry.data["password"] == ""
