"""build_device: the username/password rule, and the coordinator's no-data check."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.youless_custom import coordinator as coord
from custom_components.youless_custom.sensor import _has_value


@pytest.fixture
def api_args(monkeypatch):
    """Capture the arguments build_device passes to YoulessAPI."""
    seen = {}

    def fake(host, username, password):
        seen.update(host=host, username=username, password=password)
        return MagicMock()

    monkeypatch.setattr(coord, "YoulessAPI", fake)
    return seen


def test_password_only_sends_an_empty_username(api_args):
    # youless_api only sends Basic auth when username is not None, and an LS120
    # has no username, so "" must be passed or the password is silently ignored.
    coord.build_device({"host": "1.2.3.4", "password": "secret"})
    assert api_args == {"host": "1.2.3.4", "username": "", "password": "secret"}


def test_username_and_password_are_passed_through(api_args):
    coord.build_device({"host": "1.2.3.4", "username": "u", "password": "secret"})
    assert api_args["username"] == "u"


@pytest.mark.parametrize("data", [{"host": "1.2.3.4"}, {"host": "1.2.3.4", "password": ""}])
def test_no_password_disables_auth(api_args, data):
    coord.build_device(data)
    assert api_args["username"] is None
    assert api_args["password"] is None


@pytest.mark.parametrize(
    ("sensor", "expected"),
    [
        (None, False),  # meter missing on the device
        (SimpleNamespace(value=None), False),  # object exists, input disabled
        (SimpleNamespace(value=0), True),  # 0 is a real reading
        (SimpleNamespace(value=1.5), True),
    ],
)
def test_has_value(sensor, expected):
    assert _has_value(sensor) is expected


async def test_no_data_marks_the_update_as_failed(hass, monkeypatch):
    """A library that swallowed an HTTP error leaves no data: that must fail the update."""
    device = MagicMock(current_power_usage=None, model=None)
    entry = MagicMock(options={}, data={})
    coordinator = coord.YoulessCoordinator(hass, entry, device)
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
