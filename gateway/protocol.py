"""SAANJH LoRa P2P packet protocol (firmware <-> gateway), version 2.

One frame == one LoRa payload. Multi-byte fields are little-endian. A v2 frame is:

    magic(2) | version(1)=2 | msg_type(1) | node_id(2) | payload(n) | mac(4) | crc16(2)

* ``mac`` is HMAC-SHA256(key, header|payload) truncated to 4 bytes.
* ``crc16`` is CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) over header|payload|mac.
  It only detects radio corruption; the MAC is what authenticates the frame.

The same layout is implemented in ``firmware/rak4631_node/src/saanjh_protocol.cpp``;
keep them in sync (golden frames in ``tests/test_gateway_protocol.py`` and
``firmware/rak4631_node/test/test_native/test_protocol.cpp`` pin both sides).

Version 1 (no MAC) is still decodable when no key is configured, for fake radios and
old captures only. With a key, v1 frames and frames with a bad MAC raise ``ValueError``.
Freshness is a 16-bit ``seq`` checked against a 64-entry sliding window
(:class:`AntiReplayFilter` here, ``NodeController`` in firmware); the MAC covers it.

Messages
    0x01 TELEMETRY  node -> gateway, every ~10 s
    0x02 COMMAND    gateway -> node, discharge/cancel (re-sent as a keepalive)
    0x03 ACK        node -> gateway, accepted/refused/done/error/replay

The radio is LoRa P2P (no LoRaWAN join, no network server). Frames are <= 32 B.
"""
from dataclasses import dataclass, asdict
import hashlib
import hmac
import struct

MAGIC = b"SJ"
VERSION = 2          # authenticated frames (header | payload | mac | crc)
VERSION_V1 = 1       # legacy unauthenticated frames; accepted only without a key
MAC_LEN = 4

TELEMETRY = 0x01
COMMAND = 0x02
ACK = 0x03

F_RESERVE_OK = 1 << 0
F_OPTED_OUT = 1 << 1
F_RELAY_ENERGISED = 1 << 2
F_FAULT = 1 << 3

# Telemetry ``reserved`` field bits (firmware saanjh_protocol.h R_* mirror these).
R_TEMP_VALID = 1 << 0     # temp_c is a real sensor reading (bench1: TMP117)
R_SOC_INJECTED = 1 << 1   # soc_pct is bench-injected, not measured (env:bench1 only);
                          # the live gateway drops such telemetry unless --insecure-dev

C_DISCHARGE = 1 << 0
C_CANCEL = 1 << 1

ACK_ACCEPTED = 0
ACK_REFUSED_RESERVE = 1
ACK_REFUSED_OPT_OUT = 2
ACK_DONE = 3
ACK_ERROR = 4
ACK_REFUSED_REPLAY = 5

# Public development key. Firmware built without SAANJH_LORA_KEY_HEX uses the same
# bytes; the seeded replay and the golden-frame tests use it too. It is NOT a secret:
# the live gateway refuses to run with it unless --insecure-dev is given.
DEV_KEY = b"SAANJH-DEV-KEY-DO-NOT-DEPLOY-000"

HEADER = struct.Struct("<2sBBH")
TELEMETRY_PAYLOAD = struct.Struct("<HHHBBbH")
COMMAND_PAYLOAD = struct.Struct("<HHHHB")
ACK_PAYLOAD = struct.Struct("<HHBB")


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


@dataclass
class Telemetry:
    node_id: int
    seq: int
    battery_mv: int
    load_w: int
    soc_pct: int
    flags: int = 0
    temp_c: int = 25
    reserved: int = 0

    @property
    def reserve_ok(self) -> bool:
        return bool(self.flags & F_RESERVE_OK)

    @property
    def opted_out(self) -> bool:
        return bool(self.flags & F_OPTED_OUT)

    @property
    def relay_energised(self) -> bool:
        return bool(self.flags & F_RELAY_ENERGISED)

    @property
    def fault(self) -> bool:
        return bool(self.flags & F_FAULT)

    @property
    def temp_valid(self) -> bool:
        return bool(self.reserved & R_TEMP_VALID)

    @property
    def soc_injected(self) -> bool:
        return bool(self.reserved & R_SOC_INJECTED)

    def to_dict(self):
        d = asdict(self)
        d.update(reserve_ok=self.reserve_ok, opted_out=self.opted_out,
                 relay_energised=self.relay_energised, fault=self.fault)
        return d


@dataclass
class Command:
    node_id: int
    seq: int
    command_id: int
    duration_s: int
    power_limit_w: int
    flags: int = C_DISCHARGE

    @property
    def discharge(self) -> bool:
        return bool(self.flags & C_DISCHARGE) and not self.cancel

    @property
    def cancel(self) -> bool:
        return bool(self.flags & C_CANCEL)

    def to_dict(self):
        d = asdict(self)
        d.update(discharge=self.discharge, cancel=self.cancel)
        return d


@dataclass
class Ack:
    node_id: int
    seq: int
    command_id: int
    status: int
    soc_pct: int

    def to_dict(self):
        return asdict(self)


@dataclass
class Frame:
    msg_type: int
    node_id: int
    payload: bytes
    version: int = VERSION
    authenticated: bool = False


def compute_hmac(data: bytes, key: bytes) -> bytes:
    """4-byte truncated HMAC-SHA256 used as the frame MAC."""
    return hmac.new(key, data, hashlib.sha256).digest()[:MAC_LEN]


def verify_hmac(data: bytes, key: bytes, token: bytes) -> bool:
    """Constant-time verification of a frame MAC."""
    return hmac.compare_digest(compute_hmac(data, key), token)


def parse_key(text):
    """Parse a hex key (e.g. ``SAANJH_LORA_KEY``) of 16..64 bytes; None stays None."""
    if text is None or not str(text).strip():
        return None
    key = bytes.fromhex(str(text).strip())
    if not 16 <= len(key) <= 64:
        raise ValueError("LoRa key must be 16..64 bytes (32..128 hex characters)")
    return key


def encode_frame(msg_type: int, node_id: int, payload: bytes, key: bytes = None) -> bytes:
    """Encode a frame: v2 with MAC when ``key`` is given, legacy v1 without."""
    if not 0 < node_id < 0x10000:
        raise ValueError("node_id must be 1..65535")
    if key:
        body = HEADER.pack(MAGIC, VERSION, msg_type, node_id) + payload
        body += compute_hmac(body, key)
    else:
        body = HEADER.pack(MAGIC, VERSION_V1, msg_type, node_id) + payload
    return body + struct.pack("<H", crc16(body))


def decode_frame(raw: bytes, key: bytes = None) -> Frame:
    """Decode and check one frame.

    With ``key`` only v2 frames with a valid MAC are accepted. Without a key, v1 and v2
    frames are accepted and the MAC is NOT checked (``Frame.authenticated`` is False);
    that path is for tests, fake radios and ``--insecure-dev`` only.
    """
    if len(raw) < HEADER.size + 2:
        raise ValueError("frame too short")
    magic, version, msg_type, node_id = HEADER.unpack_from(raw)
    if magic != MAGIC:
        raise ValueError("bad magic")
    if version not in (VERSION, VERSION_V1):
        raise ValueError(f"unsupported version {version}")
    body, crc = raw[:-2], struct.unpack("<H", raw[-2:])[0]
    if crc16(body) != crc:
        raise ValueError("bad CRC")
    if msg_type not in (TELEMETRY, COMMAND, ACK):
        raise ValueError(f"unknown message type {msg_type}")
    if version == VERSION_V1:
        if key:
            raise ValueError("unauthenticated v1 frame rejected (key configured)")
        return Frame(msg_type, node_id, bytes(raw[HEADER.size:-2]), version, False)
    if len(body) < HEADER.size + MAC_LEN:
        raise ValueError("frame too short for MAC")
    signed, mac = body[:-MAC_LEN], body[-MAC_LEN:]
    authenticated = False
    if key:
        if not verify_hmac(signed, key, mac):
            raise ValueError("bad MAC")
        authenticated = True
    return Frame(msg_type, node_id, bytes(signed[HEADER.size:]), version, authenticated)


def _unpack(fmt: struct.Struct, frame: Frame, what: str):
    if len(frame.payload) != fmt.size:
        raise ValueError(f"{what} payload is {len(frame.payload)} bytes, expected {fmt.size}")
    return fmt.unpack(frame.payload)


def encode_telemetry(t: Telemetry, key: bytes = None) -> bytes:
    return encode_frame(TELEMETRY, t.node_id, TELEMETRY_PAYLOAD.pack(
        t.seq, t.battery_mv, t.load_w, t.soc_pct, t.flags, max(-128, min(127, t.temp_c)),
        t.reserved), key)


def decode_telemetry(frame: Frame) -> Telemetry:
    if frame.msg_type != TELEMETRY:
        raise ValueError("not a telemetry frame")
    seq, mv, watts, soc, flags, temp, reserved = _unpack(TELEMETRY_PAYLOAD, frame, "telemetry")
    return Telemetry(frame.node_id, seq, mv, watts, soc, flags, temp, reserved)


def encode_command(c: Command, key: bytes = None) -> bytes:
    return encode_frame(COMMAND, c.node_id, COMMAND_PAYLOAD.pack(
        c.seq, c.command_id, c.duration_s, c.power_limit_w, c.flags), key)


def decode_command(frame: Frame) -> Command:
    if frame.msg_type != COMMAND:
        raise ValueError("not a command frame")
    seq, cid, duration, limit, flags = _unpack(COMMAND_PAYLOAD, frame, "command")
    return Command(frame.node_id, seq, cid, duration, limit, flags)


def encode_ack(a: Ack, key: bytes = None) -> bytes:
    return encode_frame(ACK, a.node_id, ACK_PAYLOAD.pack(a.seq, a.command_id, a.status,
                                                         a.soc_pct), key)


def decode_ack(frame: Frame) -> Ack:
    if frame.msg_type != ACK:
        raise ValueError("not an ack frame")
    seq, cid, status, soc = _unpack(ACK_PAYLOAD, frame, "ack")
    return Ack(frame.node_id, seq, cid, status, soc)


class AntiReplayFilter:
    """16-bit sequence sliding window (RFC 4303 style); same rule as the firmware.

    A seq is fresh if it is newer than the highest seen (modulo 2^16, within half the
    sequence space), or up to ``window_size - 1`` behind it and not yet seen. Anything
    else is a replay. ``check_and_update`` records the seq when it returns True.

    Limitation: a 16-bit seq wraps (telemetry every 10 s wraps in ~7.6 days), after
    which a frame captured more than half a cycle ago looks "newer" again. Rotate the
    key before that, see docs/SECURITY.md.
    """

    def __init__(self, window_size: int = 64):
        self.window_size = window_size
        self.last_seq = None
        self.bitmap = 0      # bit i set => (last_seq - i) already seen

    def check(self, seq: int) -> bool:
        seq &= 0xFFFF
        if self.last_seq is None:
            return True
        diff = (seq - self.last_seq) & 0xFFFF
        if diff == 0:
            return False
        if diff < 0x8000:
            return True
        back = (self.last_seq - seq) & 0xFFFF
        return back < self.window_size and not (self.bitmap >> back) & 1

    def check_and_update(self, seq: int) -> bool:
        seq &= 0xFFFF
        if not self.check(seq):
            return False
        if self.last_seq is None:
            self.last_seq, self.bitmap = seq, 1
            return True
        diff = (seq - self.last_seq) & 0xFFFF
        mask = (1 << self.window_size) - 1
        if diff < 0x8000:
            self.bitmap = ((self.bitmap << diff) | 1) & mask if diff < self.window_size else 1
            self.last_seq = seq
        else:
            self.bitmap |= 1 << ((self.last_seq - seq) & 0xFFFF)
        return True
