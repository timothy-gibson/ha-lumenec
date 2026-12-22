# Lumenec for Home Assistant

This custom integration connects [Home Assistant](https://www.home-assistant.io/) to Lumenec LED dimmers on your local network. Devices are found automatically. State changes are pushed to Home Assistant instantly, and nothing goes through the cloud.

## Requirements

- A Lumenec device running firmware 1.1 or later, already set up on your Wi-Fi through its setup page.
- Home Assistant 2025.6 or later. The Lumenec icon shows from Home Assistant 2026.3; older versions show a placeholder.

## Installation

### HACS (recommended)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=timothy-gibson&repository=ha-lumenec&category=integration)

1. Select the button above to open this repository in HACS, then select **Download**.
2. Restart Home Assistant.

Or add it by hand:

1. In HACS, open the menu (⋮), choose **Custom repositories**, and add `https://github.com/timothy-gibson/ha-lumenec` with type **Integration**.
2. Search for **Lumenec**, then install it.
3. Restart Home Assistant.

### Manual

1. Copy `custom_components/lumenec` into the `custom_components` folder of your Home Assistant configuration.
2. Restart Home Assistant.

## Adding a device

Devices announce themselves on your network (`_lumenec._tcp`), so they appear under **Settings → Devices & services** as **Discovered: Lumenec**.

1. Select **Add**.
2. If the device has an **API key**, paste it. This is the key you copied from the device's setup page.

To add a device by hand, go to **Add integration → Lumenec** and enter its IP address or host name, for example `kitchen-leds.local`.

To open a device's own settings page (pins, sensors, Wi-Fi, firmware updates), use **Visit** on its device page in Home Assistant.

**If you generate a new API key** on the device later, Home Assistant shows a **re-authentication** prompt. Paste the new key there.

## What you get

| Device feature | Home Assistant entity |
|---|---|
| Main light | Light with brightness and transition. It takes the device's name. |
| Extra dimmable outputs | Lights |
| Relays | Switches |
| DHT11/DHT22, analog input | Sensors |
| Motion, door, window and button inputs | Binary sensors |
| Restart, Identify (blinks the light) | Buttons |
| Wi-Fi signal, uptime | Diagnostic sensors (disabled by default) |

When you add or remove sensors or outputs in the device's setup page, the integration reloads by itself. Entities that no longer exist on the device are removed.

## How it works

- The integration keeps a WebSocket open to each device, and the device pushes every change as it happens.
- If that connection drops, the integration polls every 30 seconds until the connection returns.
- Commands go to the device's local HTTP API.

## Troubleshooting

- **Device not discovered.** mDNS must reach Home Assistant from the device's network. Check this on VLANs and guest networks in particular. If it can't, add the device by IP address.
- **"Unknown host name" errors.** The device only answers requests addressed to its IP address or its own host name. This protects it from DNS-rebinding attacks. If you use a custom DNS alias, switch to the IP address.
- **Diagnostics.** Download them from the device page (⋮ → **Download diagnostics**). The API key, host, IP and MAC address are redacted.

## Security

- **Plain HTTP:** the devices use plain HTTP on your local network, because the ESP8266 can't serve HTTPS. The API key stops other devices and web pages from controlling the light. It does not protect against someone who can capture traffic on your network.
- **Keep it local:** don't expose Lumenec devices to the internet.

## Development

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r requirements_test.txt
.venv/bin/python -m pytest
```

On every push, CI runs `hassfest`, the HACS validation and the test suite.

## License

[MIT](LICENSE)
