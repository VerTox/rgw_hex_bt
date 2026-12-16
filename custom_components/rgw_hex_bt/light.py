from __future__ import annotations
import asyncio
import colorsys
import logging
import hashlib
from typing import Optional

from homeassistant.components.light import LightEntity, ColorMode, LightEntityFeature
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.translation import async_get_translations
from homeassistant.components.bluetooth import async_ble_device_from_address
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH
from homeassistant.components import persistent_notification

from bleak import BleakClient, BleakError

from .const import (
    DOMAIN, CONF_ADDRESS, CONF_NAME,
    WRITE_UUID, NOTIFY_UUID,
    BIND_STATUS_BOUND, BIND_STATUS_UNBIND, BIND_STATUS_TIMEOUT,
)
from .protocol import (
    make_power, make_sync,
    make_bind_type1, make_brightness, make_color,
    make_scene_mode, make_scene_speed,
)
from .scenes import scene_manager

_LOGGER = logging.getLogger(__name__)

HEARTBEAT_INTERVAL = 30
WRITE_RESPONSE = False


async def async_setup_entry(hass, entry, async_add_entities):
    address = (entry.options or {}).get(CONF_ADDRESS, entry.data[CONF_ADDRESS])
    name = (entry.options or {}).get(CONF_NAME, entry.data.get(CONF_NAME, "RGW Hex"))

    entity = RGWHexLight(hass, name, address)
    async_add_entities([entity])


class RGWHexLight(LightEntity, RestoreEntity):
    _attr_should_poll = False
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_color_mode = ColorMode.RGB
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_min_color_temp_kelvin = None
    _attr_max_color_temp_kelvin = None

    def __init__(self, hass, name: str, address: str):
        self.hass = hass
        self._attr_name = name
        self._address = address
        self._is_on: Optional[bool] = None
        self._brightness: Optional[int] = 255
        self._rgb_color: tuple[int, int, int] = (0, 0, 0)
        self._current_effect: Optional[str] = None
        self._bind_task: Optional[asyncio.Task] = None
        self._hb_task: Optional[asyncio.Task] = None
        self._stopping = False
        self._is_bound = False
        self._bind_in_progress = False
        self._client: Optional[BleakClient] = None
        self._connection_lock = asyncio.Lock()

        # Инициализируем список эффектов из менеджера сцен
        self._attr_effect_list = scene_manager.get_all_scene_names()

        machine_id = hass.data.get("core.uuid", "default_ha_id")
        combined = f"{machine_id}_{address}"
        self._bind_id = hashlib.sha256(combined.encode()).digest()[:12]

    @property
    def unique_id(self):
        return self._address.upper()

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self._address.upper())},
            "connections": {(CONNECTION_BLUETOOTH, self._address)},
            "name": self._attr_name,
            "manufacturer": "MeRGBW",
            "model": "Hexagon BT",
        }

    @property
    def is_on(self):
        return self._is_on

    @property
    def brightness(self):
        return self._brightness

    @property
    def rgb_color(self):
        return self._rgb_color

    @property
    def effect(self):
        return self._current_effect

    @property
    def icon(self):
        return "mdi:hexagon" if self._is_on else "mdi:hexagon-outline"

    async def async_added_to_hass(self):
        state = await self.async_get_last_state()
        if state and state.state in ("on", "off"):
            self._is_on = (state.state == "on")

            if state.attributes.get("brightness") is not None:
                self._brightness = state.attributes.get("brightness")
            else:
                self._brightness = 255

            if state.attributes.get("rgb_color"):
                self._rgb_color = tuple(state.attributes.get("rgb_color"))
            else:
                self._rgb_color = (0, 0, 0)

            if state.attributes.get("effect"):
                effect_name = state.attributes.get("effect")
                if scene_manager.is_valid_scene(effect_name):
                    self._current_effect = effect_name
        else:
            self._is_on = False
            self._brightness = 255
            self._rgb_color = (0, 0, 0)
            self._current_effect = None

        self.async_write_ha_state()

        self._bind_task = self.hass.loop.create_task(self._connection_manager())
        self._hb_task = self.hass.loop.create_task(self._heartbeat_loop())

    async def async_will_remove_from_hass(self):
        self._stopping = True

        for task in [self._bind_task, self._hb_task]:
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        await self._disconnect()

        self._bind_task = None
        self._hb_task = None

    async def _connection_manager(self):
        while not self._stopping:
            try:
                await self._ensure_connected()

                if not self._is_bound:
                    await self._binding_process()

                await asyncio.sleep(10)

            except Exception as e:
                _LOGGER.debug("Connection manager error: %s", e)
                await self._disconnect()
                await asyncio.sleep(5)

    async def _ensure_connected(self):
        async with self._connection_lock:
            if self._client and self._client.is_connected:
                return

            await self._disconnect()

            ble_device = async_ble_device_from_address(self.hass, self._address, connectable=True)
            if not ble_device:
                raise BleakError("BLE device not found/advertising")

            self._client = BleakClient(ble_device)
            await self._client.connect()

            await self._client.start_notify(NOTIFY_UUID, self._handle_notification)
            _LOGGER.debug("Connected to %s", self._address)

    async def _disconnect(self):
        client, self._client = self._client, None
        if client:
            # bleak keeps the per-connection D-Bus bus open until disconnect(), even after the device drops the link
            try:
                await client.disconnect()
            except Exception as e:
                _LOGGER.debug("Disconnect error: %s", e)

    async def _t(self, hass, key: str, default: str = "") -> str:
        lang = hass.config.language or "en"
        trs = await async_get_translations(hass, lang, category="component")
        return trs.get(key, default) or default

    async def _binding_process(self):
        if self._bind_in_progress or self._is_bound:
            return

        self._bind_in_progress = True
        binding_message = await self._t(
            self.hass,
            "component.rgw_hex_bt.system_health.binding_instruction",
            "To bind the device, hold any button on the controller for ~3 seconds and release",
        )
        binding_title = await self._t(
            self.hass,
            "component.rgw_hex_bt.system_health.info.binding_title",
            "MeRGBW Hexagon BT - Binding",
        )

        persistent_notification.async_create(
            self.hass,
            binding_message,
            title=binding_title,
            notification_id=f"{DOMAIN}_{self._address}_bind",
        )

        try:
            max_attempts = 60
            attempt = 0

            while not self._is_bound and not self._stopping and attempt < max_attempts:
                try:
                    if self._client and self._client.is_connected:
                        await self._client.write_gatt_char(WRITE_UUID, make_bind_type1(self._bind_id),
                                                           response=WRITE_RESPONSE)
                        _LOGGER.debug("Bind command #%d sent", attempt + 1)

                    attempt += 1
                    await asyncio.sleep(3)

                except Exception as e:
                    _LOGGER.debug("Bind command error: %s", e)
                    break

            if self._is_bound:
                _LOGGER.info("Binding successful!")
            else:
                _LOGGER.warning("Binding failed")

        finally:
            self._bind_in_progress = False
            persistent_notification.async_dismiss(self.hass, f"{DOMAIN}_{self._address}_bind")

    def _handle_notification(self, characteristic, data: bytearray):
        if len(data) < 5:
            return

        cmd = data[1]
        if cmd == 0x0E:
            status = data[4]

            if status == BIND_STATUS_BOUND:
                _LOGGER.info("Binding successful!")
                self._is_bound = True
            elif status == BIND_STATUS_UNBIND:
                _LOGGER.debug("Device not bound yet, continuing attempts...")
            elif status == BIND_STATUS_TIMEOUT:
                _LOGGER.warning("Binding timeout!")
            else:
                _LOGGER.debug("Unknown binding status: %d", status)
        elif cmd == 0x00:
            if len(data) >= 5:
                power_status = data[4]
                old_is_on = self._is_on
                self._is_on = (power_status == 1)
                if old_is_on != self._is_on:
                    self.async_write_ha_state()
                    _LOGGER.debug("Status updated: %s", "ON" if self._is_on else "OFF")
        elif cmd == 0x03:
            _LOGGER.debug("Color command response received")
        elif cmd == 0x05:
            _LOGGER.debug("Brightness command response received")
        elif cmd == 0x06:
            _LOGGER.debug("Scene mode command response received")
        elif cmd == 0x0F:
            _LOGGER.debug("Scene speed command response received")
        else:
            _LOGGER.debug("Unknown command response: %s %s", cmd, data.hex())

    async def _send_command(self, command: bytes):
        async with self._connection_lock:
            if not self._client or not self._client.is_connected:
                raise BleakError("Not connected to device")
            await self._client.write_gatt_char(WRITE_UUID, command, response=WRITE_RESPONSE)

    async def _heartbeat_loop(self):
        await asyncio.sleep(10)

        while not self._stopping:
            try:
                if self._is_bound:
                    await self._send_command(make_sync())
                    _LOGGER.debug("Heartbeat sent")
            except Exception as e:
                _LOGGER.debug("Heartbeat failed: %s", e)

            await asyncio.sleep(HEARTBEAT_INTERVAL)

    async def async_turn_on(self, **kwargs):
        try:
            if not self._is_bound:
                _LOGGER.warning("Device not bound yet, cannot turn on")
                return

            if "brightness" in kwargs:
                self._brightness = kwargs["brightness"]
                brightness_pct = int((self._brightness / 255) * 100)
                await self._send_command(make_brightness(brightness_pct))

                self.async_write_ha_state()
                return

            if "rgb_color" in kwargs:
                self._rgb_color = kwargs["rgb_color"]
                hue, sat = self.rgb_to_device_hsv(*self._rgb_color)
                await self._send_command(make_color(hue, sat / 100))

                self._current_effect = None
                self.async_write_ha_state()
                return

            if "effect" in kwargs:
                effect_name = kwargs["effect"]
                scene_data = scene_manager.get_scene_by_name(effect_name)
                if scene_data:
                    await self._send_command(make_scene_mode(scene_data.index))
                    await asyncio.sleep(0.1)
                    await self._send_command(make_scene_speed(scene_data.speed))

                    self._current_effect = effect_name
                    self._rgb_color = (255, 255, 255)

                    self.async_write_ha_state()
                    return
                else:
                    _LOGGER.warning("Unknown effect: %s", effect_name)

            await self._send_command(make_power(True))
            self._is_on = True
            self.async_write_ha_state()

        except Exception as e:
            _LOGGER.warning("Turn on failed: %s", e)

    def rgb_to_device_hsv(self, r, g, b):
        r_norm = r / 255.0
        g_norm = g / 255.0
        b_norm = b / 255.0

        h, s, v = colorsys.rgb_to_hsv(r_norm, g_norm, b_norm)

        device_hue = h * 360.0
        device_sat = s * 100.0

        return device_hue, device_sat

    async def async_turn_off(self, **kwargs):
        try:
            if not self._is_bound:
                _LOGGER.warning("Device not bound yet, cannot turn off")
                return

            await self._send_command(make_power(False))
            self._is_on = False
            self.async_write_ha_state()
        except Exception as e:
            _LOGGER.warning("Turn off failed: %s", e)
