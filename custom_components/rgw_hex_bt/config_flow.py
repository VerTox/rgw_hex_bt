from __future__ import annotations
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)

from .const import (
    DOMAIN, SERVICE_UUID, ADV_UUID,
    CONF_ADDRESS, CONF_NAME,
)


class RGWHexBTConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_bluetooth(self, discovery_info: BluetoothServiceInfoBleak):
        address = discovery_info.device.address
        name = discovery_info.name or f"RGW Hex {address[-5:]}"
        await self.async_set_unique_id(address.upper(), raise_on_progress=False)

        self._abort_if_unique_id_configured()

        self._discovery = {"address": address, "name": name}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(self, user_input=None):
        d = getattr(self, "_discovery", None) or {}
        address = d.get("address")
        name = d.get("name") or "RGW Hex"

        if user_input is not None:
            if user_input.get("action") == "ignore":
                await self.async_set_unique_id(address.upper())
                return self.async_abort(reason="ignored") 

            return self.async_create_entry(
                title=name,
                data={CONF_ADDRESS: address, CONF_NAME: name},
            )

        # Show confirmation form
        schema = vol.Schema({
            vol.Required("action", default="add"): vol.In({
                "add": f"Add {name} ({address})",
                "ignore": "Ignore this device",
            })
        })
        return self.async_show_form(step_id="bluetooth_confirm", data_schema=schema)

    async def async_step_user(self, user_input=None):
        errors = {}

        devices = []
        for info in async_discovered_service_info(self.hass):
            service_uuids = {s.lower() for s in (info.service_uuids or [])}
            if SERVICE_UUID.lower() in service_uuids or ADV_UUID.lower() in service_uuids:
                name = info.name or info.device.address
                devices.append((name, info.device.address))

        schema = vol.Schema({
            vol.Required(CONF_ADDRESS): vol.In({addr: f"{name} ({addr})" for name, addr in devices}) if devices else str,
            vol.Optional(CONF_NAME, default="RGW Hex"): str,
        })

        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            name = user_input.get(CONF_NAME) or "RGW Hex"
            
            data = {
                CONF_ADDRESS: address,
                CONF_NAME: name,
            }

            await self.async_set_unique_id(address.upper())
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=name or address, data=data)

        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

