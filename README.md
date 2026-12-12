<img src="custom_components/youless_custom/brand/icon@2x.png" alt="YouLess (custom) icon" width="96" height="96">

# YouLess (custom) — Home Assistant integration

A custom Home Assistant integration for the YouLess energy monitor (LS110 / LS120),
built because the built-in `youless` integration does not let you set a **poll interval**.

Uses its own domain (`youless_custom`), so it runs alongside the built-in integration
without conflict.

## Features

- Configurable poll interval (set at setup, changeable afterwards via **Configure**).
- Optional username / password fields (see the note under Configuration: not supported on current firmware).
- Sensors are created only for the meters your device actually exposes
  (power usage, energy high/low/total, delivery high/low, gas, water, S0 extra,
  and per-phase values where available).
- Sensors are grouped into up to 5 devices (**Power**, **Delivery**, **Gas**,
  **Water**, **Extra**). The same as the built-in `youless` integration.

## Installation (HACS custom repository)

1. In HACS, open the three-dot menu → **Custom repositories**.
2. Add `https://github.com/AToom74/ha-youless-custom` with category **Integration**.
3. Install **YouLess (custom)** from HACS, then restart Home Assistant.
4. **Settings → Devices & services → Add integration → "YouLess (custom)"**.

## Configuration

Enter the host / IP address of the device. Leave username and password empty.
Set an initial poll interval; you can change it later via **Configure** on the integration.
If the address or password of the device changes, use **Reconfigure** on the integration; it
only accepts the same physical device (checked on its MAC address).

> **Password-protected devices are not supported on current firmware.** An LS120 with
> firmware 1.6.0-EL and a password set answers its data endpoints with 403: it ignores HTTP
> Basic authentication, which is all `youless_api` sends, and expects a login via
> `/L?w=<password>` with a session cookie. Without a working login the integration gets no data.
> Remove the password in the YouLess web interface. The username and password fields stay
> available for devices where Basic authentication still works (not verified).

> Do not set the interval extremely low: the device uses a short HTTP timeout and refreshes
> power roughly once per second, with gas/water far slower. The default of 10 seconds is a
> sensible starting point.

## Releases

See the [releases page](https://github.com/AToom74/ha-youless-custom/releases) for what changed per version.

## Development

Tests run against the newest Home Assistant that `pytest-homeassistant-custom-component`
supports (it needs Python 3.14 or newer):

```bash
pip install -r requirements_test.txt
pytest
```
