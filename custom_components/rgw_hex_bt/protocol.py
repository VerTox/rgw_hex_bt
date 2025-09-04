from __future__ import annotations
import logging

HEADER = 0x55
SEQ = 0xFF

CMD_SYNC = 0x00
CMD_POWER = 0x01
CMD_SET_COLOR = 0x03
CMD_SET_BRIGHTNESS = 0x05
CMD_SET_MODE = 0x06
CMD_BIND = 0x0E
CMD_SET_MODE_SPEED = 0x0F

_LOGGER = logging.getLogger(__name__)


def checksum(frame: list[int]) -> int:
    s = sum(frame) & 0xFF
    return (~s) & 0xFF


def make_sync() -> bytes:
    frame = [HEADER, CMD_SYNC, SEQ, 0x05]
    frame.append(checksum(frame))
    return bytes(frame)


def make_power(on: bool) -> bytes:
    frame = [HEADER, CMD_POWER, SEQ, 0x06, 0x01 if on else 0x00]
    frame.append(checksum(frame))
    return bytes(frame)

def make_brightness(brightness: int) -> bytes:
    if not (0 <= brightness <= 100):
        raise ValueError("brightness must be between 0 and 100")

    if brightness > 95:
        brightness = 95

    device_brightness = (brightness + 5) * 10

    high_byte = (device_brightness >> 8) & 0xFF
    low_byte = device_brightness & 0xFF

    frame = [HEADER, CMD_SET_BRIGHTNESS, SEQ, 0x07, high_byte, low_byte]
    frame.append(checksum(frame))
    return bytes(frame)


def make_color(hue: float, saturation: float) -> bytes:
    device_hue = int(hue) % 360
    device_sat = int(saturation * 1000)

    hue_bytes = [
        (device_hue >> 24) & 0xFF,
        (device_hue >> 16) & 0xFF,
        (device_hue >> 8) & 0xFF,
        device_hue & 0xFF
    ]

    sat_bytes = [
        (device_sat >> 24) & 0xFF,
        (device_sat >> 16) & 0xFF,
        (device_sat >> 8) & 0xFF,
        device_sat & 0xFF
    ]

    frame = [HEADER, CMD_SET_COLOR, SEQ, 0x08,
             hue_bytes[2], hue_bytes[3], sat_bytes[2], sat_bytes[3]]
    frame.append(checksum(frame))
    return bytes(frame)


def make_scene_mode(scene_index: int) -> bytes:
    if not (0 <= scene_index <= 65535):
        raise ValueError("scene_index must be between 0 and 65535")

    high_byte = (scene_index >> 8) & 0xFF
    low_byte = scene_index & 0xFF

    frame = [HEADER, CMD_SET_MODE, SEQ, 0x07, high_byte, low_byte]
    frame.append(checksum(frame))

    return bytes(frame)


def make_scene_speed(speed: int) -> bytes:
    if not (0 <= speed <= 100):
        raise ValueError("speed must be between 0 and 100")

    frame = [HEADER, CMD_SET_MODE_SPEED, SEQ, 0x06, speed]
    frame.append(checksum(frame))

    return bytes(frame)


def make_bind_type1(bind_id_12bytes: bytes) -> bytes:
    if len(bind_id_12bytes) != 12:
        raise ValueError("bind_id_12bytes must be exactly 12 bytes")
    frame = [HEADER, CMD_BIND, SEQ, 0x11] + list(bind_id_12bytes)
    frame.append(checksum(frame))
    return bytes(frame)
