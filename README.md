[![](https://img.shields.io/github/v/release/VerTox/rgw_hex_bt.svg?style=flat-square)](https://github.com/VerTox/rgw_hex_bt/releases/latest) [![](https://img.shields.io/badge/HACS-Custom-orange.svg?style=flat-square)](https://github.com/custom-components/hacs)

# MeRGBW Hexagon BT

MeRGBW Hexagon BT is a custom integration for Home Assistant that allows you to control RGBW LEDs via Bluetooth.

## Features

- turn on/off
- set color
- set brightness
- set scene

## Installation

### *Manual*
Place the `custom_components` folder in your configuration directory (or add its contents to an existing `custom_components` folder).
It should look similar to this:
```
<config directory>/
|-- custom_components/
|   |-- rgw_hex_bt/
|       |-- __init__.py
|       |-- bluetooth.py
|       |-- config_flow.py
|       |-- light.py
|       |-- const.py
|       |-- etc...
```

### HACS
If you want HACS to handle installation and updates, add SmartIR as a [custom repository](https://hacs.xyz/docs/faq/custom_repositories/)
<br><br>