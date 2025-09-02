from __future__ import annotations
import asyncio
import logging
import hashlib
from typing import Optional

from homeassistant.components.light import LightEntity
from homeassistant.helpers.restore_state import RestoreEntity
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
    make_bind_type1,
)

_LOGGER = logging.getLogger(__name__)

HEARTBEAT_INTERVAL = 30
WRITE_RESPONSE = False

async def async_setup_entry(hass, entry, async_add_entities):
    address = (entry.options or {}).get(CONF_ADDRESS, entry.data[CONF_ADDRESS])
    name    = (entry.options or {}).get(CONF_NAME,    entry.data.get(CONF_NAME, "RGW Hex"))

    entity = RGWHexLight(hass, name, address)
    async_add_entities([entity])

class RGWHexLight(LightEntity, RestoreEntity):
    _attr_should_poll = False

    def __init__(self, hass, name: str, address: str):
        self.hass = hass
        self._attr_name = name
        self._address = address
        self._is_on: Optional[bool] = None
        self._bind_task: Optional[asyncio.Task] = None
        self._hb_task: Optional[asyncio.Task] = None
        self._stopping = False
        self._is_bound = False
        self._bind_in_progress = False
        self._client: Optional[BleakClient] = None
        self._connection_lock = asyncio.Lock()

        machine_id = hass.data.get("core.uuid", "default_ha_id")
        combined = f"{machine_id}_{address}"
        self._bind_id = hashlib.sha256(combined.encode()).digest()[:12]

    # identity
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

    async def async_added_to_hass(self):
        state = await self.async_get_last_state()
        if state and state.state in ("on", "off"):
            self._is_on = (state.state == "on")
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

        if self._client and self._client.is_connected:
            await self._client.disconnect()
        
        self._bind_task = None
        self._hb_task = None
        self._client = None

    async def _connection_manager(self):
        while not self._stopping:
            try:
                await self._ensure_connected()

                if not self._is_bound:
                    await self._binding_process()

                await asyncio.sleep(10)
                
            except Exception as e:
                _LOGGER.debug("Ошибка в connection_manager: %s", e)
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
            _LOGGER.debug("Подключено к %s", self._address)
            
    async def _disconnect(self):
        if self._client:
            try:
                if self._client.is_connected:
                    await self._client.disconnect()
            except Exception:
                pass
            self._client = None
            
    async def _binding_process(self):
        if self._bind_in_progress or self._is_bound:
            return
            
        self._bind_in_progress = True
        persistent_notification.async_create(
            self.hass,
            "Для привязки удерживайте кнопку на контроллере ~3 сек и отпустите.",
            title="RGW Hex BT — привязка",
            notification_id=f"{DOMAIN}_{self._address}_bind",
        )
        
        try:
            max_attempts = 60
            attempt = 0
            
            while not self._is_bound and not self._stopping and attempt < max_attempts:
                try:
                    if self._client and self._client.is_connected:
                        await self._client.write_gatt_char(WRITE_UUID, make_bind_type1(self._bind_id), response=WRITE_RESPONSE)
                        _LOGGER.debug("Отправлена команда bind #%d", attempt + 1)
                        
                    attempt += 1
                    await asyncio.sleep(3)
                    
                except Exception as e:
                    _LOGGER.debug("Ошибка при отправке bind: %s", e)
                    break
                    
            if self._is_bound:
                _LOGGER.info("Привязка успешна!")
            else:
                _LOGGER.warning("Привязка не удалась")
                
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
                _LOGGER.info("Привязка успешна!")
                self._is_bound = True
            elif status == BIND_STATUS_UNBIND:
                _LOGGER.debug("Устройство ещё не привязано, продолжаем попытки...")
            elif status == BIND_STATUS_TIMEOUT:
                _LOGGER.warning("Таймаут привязки!")
            else:
                _LOGGER.debug("Неизвестный статус привязки: %d", status)
        elif cmd == 0x00:
            if len(data) >= 5:
                power_status = data[4]
                old_is_on = self._is_on
                self._is_on = (power_status == 1)
                if old_is_on != self._is_on:
                    self.async_write_ha_state()
                    _LOGGER.debug("Обновлен статус: %s", "ON" if self._is_on else "OFF")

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

    # ---- commands ----
    async def async_turn_on(self, **kwargs):
        try:
            if not self._is_bound:
                _LOGGER.warning("Device not bound yet, cannot turn on")
                return
                
            await self._send_command(make_power(True))
            self._is_on = True
            self.async_write_ha_state()
        except Exception as e:
            _LOGGER.warning("Turn on failed: %s", e)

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