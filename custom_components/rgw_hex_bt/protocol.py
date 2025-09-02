from __future__ import annotations

HEADER = 0x55
SEQ = 0xFF

CMD_SYNC  = 0x00
CMD_POWER = 0x01
CMD_BIND  = 0x0E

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

def make_bind_type1(bind_id_12bytes: bytes) -> bytes:
    if len(bind_id_12bytes) != 12:
        raise ValueError("bind_id_12bytes must be exactly 12 bytes")
    frame = [HEADER, CMD_BIND, SEQ, 0x11] + list(bind_id_12bytes)
    frame.append(checksum(frame))
    return bytes(frame)