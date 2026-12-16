import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from custom_components.rgw_hex_bt.light import RGWHexLight


def make_light():
    return RGWHexLight(SimpleNamespace(data={}), "Test", "FF:FF:11:A3:B5:A9")


def make_dropped_client():
    return SimpleNamespace(is_connected=False, disconnect=AsyncMock())


class DisconnectTest(unittest.IsolatedAsyncioTestCase):
    async def test_disconnect_releases_client_dropped_by_device(self):
        light = make_light()
        client = make_dropped_client()
        light._client = client

        await light._disconnect()

        client.disconnect.assert_awaited_once()
        self.assertIsNone(light._client)

    async def test_remove_from_hass_releases_client_dropped_by_device(self):
        light = make_light()
        client = make_dropped_client()
        light._client = client

        await light.async_will_remove_from_hass()

        client.disconnect.assert_awaited_once()
        self.assertIsNone(light._client)

    async def test_disconnect_clears_client_even_if_disconnect_fails(self):
        light = make_light()
        client = make_dropped_client()
        client.disconnect.side_effect = RuntimeError("boom")
        light._client = client

        await light._disconnect()

        self.assertIsNone(light._client)


if __name__ == "__main__":
    unittest.main()
