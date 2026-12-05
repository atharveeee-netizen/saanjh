"""SX1262 SPI driver against the Semtech SX1261/2 datasheet (fix round FR-A, item 5).

Extends the GW-08 checks in tests/test_remediation.py: CalibrateImage band for
863-870 MHz, the TCXO start-up delay in 15.625 us units, and dropping a packet whose
RxDone comes with CrcErr or HeaderErr. A fake SPI bus records every command.
"""
import pytest

from gateway import lora_driver as L


class _GPIO:
    LOW, HIGH = 0, 1

    @staticmethod
    def input(pin):
        return 1 if pin == "dio1" else 0

    @staticmethod
    def output(pin, v):
        pass


def _driver(irq=L.IRQ_RX_DONE, tcxo_voltage=None):
    d = object.__new__(L.SX1262Driver)
    calls = []

    class SPI:
        def xfer2(self, data):
            calls.append(list(data))
            if data[0] == L.GET_RX_BUFFER:
                return [0, 0, 5, 0x10]
            if data[0] == L.READ_BUFFER:
                return [0, 0, 0] + [0xAA] * 5
            if data[0] == L.GET_IRQ:
                return [0, 0, (irq >> 8) & 0xFF, irq & 0xFF]
            return [0] * len(data)

    d.spi, d.GPIO, d.busy_pin, d.dio1_pin, d.txen_pin = SPI(), _GPIO, "busy", "dio1", None
    d.frequency_hz, d.tx_dbm, d.tcxo_voltage = L.FREQ_HZ, L.TX_DBM, tcxo_voltage
    return d, calls


def _sent(calls, opcode):
    return [c for c in calls if c[0] == opcode]


def test_calibrate_image_is_the_863_870_mhz_band():
    d, calls = _driver()
    d._configure()
    cal = _sent(calls, L.CALIBRATE_IMAGE)
    assert cal == [[L.CALIBRATE_IMAGE, 0xD7, 0xDB]]
    assert 863_000_000 <= L.FREQ_HZ <= 870_000_000


def test_tcxo_delay_is_about_5_ms_in_15_625_us_units():
    d, calls = _driver(tcxo_voltage=1.8)
    d._configure()
    tcxo = _sent(calls, L.SET_TCXO)
    assert len(tcxo) == 1 and tcxo[0][1] == 0x02          # 1.8 V
    steps = int.from_bytes(bytes(tcxo[0][2:5]), "big")
    assert steps == 0x000140
    assert 4500 <= steps * 15.625 <= 5500


def test_no_tcxo_command_without_tcxo():
    d, calls = _driver()
    d._configure()
    assert not _sent(calls, L.SET_TCXO)


@pytest.mark.parametrize("irq", [L.IRQ_RX_DONE | L.IRQ_CRC_ERR,
                                 L.IRQ_RX_DONE | L.IRQ_HEADER_ERR,
                                 L.IRQ_CRC_ERR, L.IRQ_TIMEOUT])
def test_corrupted_or_missing_packet_is_dropped(irq):
    d, calls = _driver(irq=irq)
    assert d.recv(timeout_s=0.01) is None
    assert not _sent(calls, L.READ_BUFFER), "a CRC-failed packet must not be read out"


def test_clean_rx_done_is_read():
    d, _ = _driver(irq=L.IRQ_RX_DONE)
    assert d.recv(timeout_s=0.01) == b"\xAA" * 5
