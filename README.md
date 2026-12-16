# MeRGBW Hexagon BT

[![Release](https://img.shields.io/github/v/release/VerTox/rgw_hex_bt.svg?style=flat-square)](https://github.com/VerTox/rgw_hex_bt/releases/latest) [![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg?style=flat-square)](https://hacs.xyz/docs/faq/custom_repositories/)

Home Assistant integration for MeRGBW Hexagon Bluetooth lights. It talks to the light directly over Bluetooth LE, without a cloud or the vendor app.

## Features

- Turn on and off
- Color and brightness
- 33 built-in scenes, available as light effects
- Bluetooth discovery
- Automatic reconnection when the light comes back in range or is powered on
- English and Russian translations

## Requirements

- Home Assistant 2025.7.0 or newer
- The [Bluetooth](https://www.home-assistant.io/integrations/bluetooth/) integration with an adapter in range of the light

## Installation

### HACS

1. In HACS, open the menu in the top right corner and select **Custom repositories**.
2. Add `https://github.com/VerTox/rgw_hex_bt` with the **Integration** type.
3. Find **MeRGBW Hexagon BT**, download it and restart Home Assistant.

### Manual

Copy `custom_components/rgw_hex_bt` from this repository into the `custom_components` folder of your Home Assistant configuration directory, then restart Home Assistant.

## Setup

1. Power on the light.
2. Open **Settings → Devices & services**. The light should appear as discovered. If it does not, select **Add integration** and search for **MeRGBW Hexagon BT**.
3. When the binding notification appears, hold any button on the controller for about 3 seconds and release it.

The light cannot be controlled until binding succeeds.

## Troubleshooting

To get detailed logs, add this to `configuration.yaml` and restart Home Assistant:

```yaml
logger:
  logs:
    custom_components.rgw_hex_bt: debug
```

`BLE device not found/advertising` means the light is powered off or out of range. The integration keeps retrying every 5 seconds.

Report problems in [GitHub issues](https://github.com/VerTox/rgw_hex_bt/issues).
