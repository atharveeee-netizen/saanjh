"""Protocol parity, CRC and fail-safe node behaviour."""
import pytest

from gateway.nodes import NodeState
from gateway.protocol import (ACK_ACCEPTED, ACK_ERROR, ACK_REFUSED_OPT_OUT,
                              ACK_REFUSED_REPLAY, C_CANCEL, DEV_KEY,
                              ACK_REFUSED_RESERVE, C_DISCHARGE, Command,
                              F_RESERVE_OK, Telemetry, Ack, crc16, decode_ack,
                              decode_command, decode_frame, decode_telemetry,
                              encode_ack, encode_command, encode_telemetry)


def test_crc16_check_value():
    assert crc16(b"123456789") == 0x29B1


# Golden v2 frames with the public DEV_KEY. The same hex strings are asserted by the
# firmware Unity tests (test_protocol.cpp), so both codecs agree byte for byte.
GOLDEN_TELEMETRY = "534a0201650001000c305e0150011f00004bc13179bd76"
GOLDEN_COMMAND = "534a02026500020007008c0a5e01017a4323704f65"
GOLDEN_ACK = "534a02036500020007000050f00ff581973b"


def test_dev_key_matches_firmware_default():
    assert DEV_KEY.hex() == "5341414e4a482d4445562d4b45592d444f2d4e4f542d4445504c4f592d303030"


def test_golden_telemetry_frame():
    raw = encode_telemetry(Telemetry(101, 1, 12300, 350, 80, F_RESERVE_OK, 31, 0), key=DEV_KEY)
    assert raw.hex() == GOLDEN_TELEMETRY
    assert decode_frame(raw, key=DEV_KEY).authenticated


def test_golden_command_frame():
    raw = encode_command(Command(101, 2, 7, 2700, 350, C_DISCHARGE), key=DEV_KEY)
    assert raw.hex() == GOLDEN_COMMAND


def test_golden_ack_frame():
    raw = encode_ack(Ack(101, 2, 7, ACK_ACCEPTED, 80), key=DEV_KEY)
    assert raw.hex() == GOLDEN_ACK


def test_wrong_key_and_v1_rejected_when_key_set():
    raw = bytes.fromhex(GOLDEN_COMMAND)
    with pytest.raises(ValueError, match="bad MAC"):
        decode_frame(raw, key=b"k" * 32)
    v1 = encode_command(Command(101, 2, 7, 2700, 350, C_DISCHARGE))
    with pytest.raises(ValueError, match="v1"):
        decode_frame(v1, key=DEV_KEY)


def test_v2_frame_decodes_without_key_but_is_not_authenticated():
    frame = decode_frame(bytes.fromhex(GOLDEN_TELEMETRY))
    assert frame.version == 2 and frame.authenticated is False


@pytest.mark.parametrize("msg", [
    Telemetry(101, 65535, 11800, 0, 0, 0, -10, 0),
    Telemetry(1, 0, 13600, 700, 100, 0b1111, 70, 1),
])
def test_telemetry_roundtrip(msg):
    assert decode_telemetry(decode_frame(encode_telemetry(msg))) == msg


def test_command_roundtrip():
    msg = Command(103, 9, 60000, 2700, 500, C_DISCHARGE)
    assert decode_command(decode_frame(encode_command(msg))) == msg


def test_ack_roundtrip():
    msg = Ack(102, 4, 99, ACK_REFUSED_RESERVE, 70)
    assert decode_ack(decode_frame(encode_ack(msg))) == msg


def test_bad_crc_rejected():
    raw = bytearray(encode_telemetry(Telemetry(101, 1, 12000, 300, 80, 0, 30, 0)))
    raw[-1] ^= 0xFF
    with pytest.raises(ValueError, match="bad CRC"):
        decode_frame(bytes(raw))


def test_bad_magic_rejected():
    raw = bytearray(encode_telemetry(Telemetry(101, 1, 12000, 300, 80, 0, 30, 0)))
    raw[0] = ord("X")
    with pytest.raises(ValueError, match="bad magic"):
        decode_frame(bytes(raw))


def test_frame_is_short():
    raw = encode_telemetry(Telemetry(101, 1, 12300, 350, 80, F_RESERVE_OK, 31, 0), key=DEV_KEY)
    assert len(raw) <= 32


def test_node_refuses_below_reserve():
    node = NodeState(node_id=101, soc=69.9)
    assert node.apply_command(Command(101, 1, 1, 60, 300, C_DISCHARGE)) == ACK_REFUSED_RESERVE
    assert node.relay is False


def test_node_refuses_when_opted_out_even_with_full_battery():
    node = NodeState(node_id=101, soc=100.0, opted_out=True)
    assert node.apply_command(Command(101, 1, 1, 60, 300, C_DISCHARGE)) == ACK_REFUSED_OPT_OUT
    assert node.relay is False


def test_node_discharge_stops_at_reserve():
    node = NodeState(node_id=101, soc=70.2, capacity_wh=100.0, load_w=700.0)
    node.apply_command(Command(101, 1, 1, 3600, 700, C_DISCHARGE))
    for _ in range(10):
        node.tick(60.0)
    assert node.soc >= 70.0 - 1e-9
    assert node.relay is False


def test_command_expiry_opens_relay():
    node = NodeState(node_id=101, soc=90.0)
    node.apply_command(Command(101, 1, 1, 10, 300, C_DISCHARGE))
    assert node.relay is True
    node.tick(11.0)
    assert node.relay is False


def test_node_model_matches_firmware_ack_codes():
    node = NodeState(node_id=101, soc=90.0)
    assert node.apply_command(Command(101, 1, 1, 0, 300, C_DISCHARGE)) == ACK_ERROR
    assert node.apply_command(Command(101, 2, 2, 60, 0, C_DISCHARGE)) == ACK_ERROR
    assert node.apply_command(Command(101, 3, 3, 60, 300, C_DISCHARGE)) == ACK_ACCEPTED
    # Replaying seq 3 (or any already-seen seq) is refused, like the firmware window.
    assert node.apply_command(Command(101, 3, 3, 60, 300, C_DISCHARGE)) == ACK_REFUSED_REPLAY
    assert node.apply_command(Command(101, 4, 4, 0, 0, C_CANCEL)) == ACK_ACCEPTED
    assert node.relay is False


def test_node_gateway_heartbeat_timeout():
    node = NodeState(node_id=101, soc=90.0, gateway_timeout_s=120.0)
    node.apply_command(Command(101, 1, 1, 2700, 300, C_DISCHARGE))
    for _ in range(11):
        node.tick(10.0)
    assert node.relay is True
    node.tick(10.0)
    assert node.relay is False


def test_node_stops_when_load_exceeds_power_limit():
    node = NodeState(node_id=101, soc=90.0, load_w=500.0)
    node.apply_command(Command(101, 1, 1, 2700, 300, C_DISCHARGE))
    node.tick(4.0)
    assert node.relay is True
    node.tick(2.0)
    assert node.relay is False and node.last_ack == ACK_ERROR
