from __future__ import annotations
from homeassistant.components.bluetooth.match import BluetoothCallbackMatcher
from homeassistant.components.bluetooth import BluetoothScanningMode
from .const import SERVICE_UUID

MATCHER = BluetoothCallbackMatcher(
    service_uuid=SERVICE_UUID,
    connectable=True,
)
SCAN_MODE = BluetoothScanningMode.ACTIVE