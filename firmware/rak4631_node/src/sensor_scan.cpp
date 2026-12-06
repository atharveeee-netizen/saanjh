// Boot-time I2C inventory (bench1 / native tests only; empty in node envs).
#include "sensor_scan.h"

#if SAANJH_BENCH_ONE_BOARD || defined(SAANJH_NATIVE_TEST)

#include <stdio.h>

namespace saanjh {
namespace sensors {

bool tmp117_id_ok(uint16_t device_id_reg) { return (device_id_reg & 0x0FFF) == 0x0117; }
bool bme68x_id_ok(uint8_t chip_id) { return chip_id == 0x61; }
bool lis3dh_id_ok(uint8_t who_am_i) { return who_am_i == 0x33; }
bool ina226_id_ok(uint16_t mfg_id) { return mfg_id == 0x5449; }

uint8_t sensirion_crc8(const uint8_t* data, size_t len) {
  uint8_t crc = 0xFF;
  for (size_t i = 0; i < len; ++i) {
    crc ^= data[i];
    for (int b = 0; b < 8; ++b) {
      crc = (crc & 0x80) ? static_cast<uint8_t>((crc << 1) ^ 0x31)
                         : static_cast<uint8_t>(crc << 1);
    }
  }
  return crc;
}

bool sensirion_word_ok(const uint8_t word[3]) {
  return sensirion_crc8(word, 2) == word[2];
}

namespace {

// Reads a big-endian register of `n` (1 or 2) bytes.
bool read_id(const I2cBus& bus, uint8_t addr, uint8_t reg, size_t n, uint16_t& out) {
  if (bus.read_reg == nullptr) return false;
  uint8_t buf[2] = {0, 0};
  if (!bus.read_reg(bus.ctx, addr, reg, buf, n)) return false;
  out = n == 2 ? static_cast<uint16_t>((buf[0] << 8) | buf[1]) : buf[0];
  return true;
}

// Tries each candidate address: the first matching ID wins; an ACK with a wrong ID is
// remembered as Unexpected unless a later candidate matches.
void probe_reg(const I2cBus& bus, SensorEntry& e, const uint8_t* addrs, size_t naddrs,
               uint8_t reg, size_t n, bool (*match)(uint16_t)) {
  e.state = SensorState::Absent;
  e.addr = addrs[0];
  e.id_value = 0;
  for (size_t i = 0; i < naddrs; ++i) {
    uint16_t v = 0;
    if (!read_id(bus, addrs[i], reg, n, v)) continue;
    if (match(v)) {
      e.state = SensorState::Ok;
      e.addr = addrs[i];
      e.id_value = v;
      return;
    }
    if (e.state == SensorState::Absent) {
      e.state = SensorState::Unexpected;
      e.addr = addrs[i];
      e.id_value = v;
    }
  }
}

bool m_tmp117(uint16_t v) { return tmp117_id_ok(v); }
bool m_bme68x(uint16_t v) { return bme68x_id_ok(static_cast<uint8_t>(v)); }
bool m_lis3dh(uint16_t v) { return lis3dh_id_ok(static_cast<uint8_t>(v)); }
bool m_ina226(uint16_t v) { return ina226_id_ok(v); }

}  // namespace

void scan(const I2cBus& bus, Inventory& out) {
  out = Inventory{};
  for (size_t i = 0; i < SENSOR_COUNT; ++i) {
    out.entries[i].id = static_cast<SensorId>(i);
  }
  if (bus.probe != nullptr) {
    for (uint8_t a = 0x08; a <= 0x77; ++a) {
      if (bus.probe(bus.ctx, a)) {
        out.ack_bitmap[a >> 3] |= static_cast<uint8_t>(1u << (a & 7));
        ++out.ack_count;
      }
    }
  }

  static const uint8_t tmp117[] = {TMP117_ADDR};
  static const uint8_t bme[] = {BME68X_ADDR_HI, BME68X_ADDR_LO};
  static const uint8_t lis[] = {LIS3DH_ADDR_LO, LIS3DH_ADDR_HI};
  static const uint8_t ina[] = {INA226_ADDR};
  probe_reg(bus, out.entries[static_cast<size_t>(SensorId::Tmp117)], tmp117, 1,
            TMP117_REG_ID, 2, m_tmp117);
  probe_reg(bus, out.entries[static_cast<size_t>(SensorId::Bme68x)], bme, 2,
            BME68X_REG_CHIP_ID, 1, m_bme68x);
  probe_reg(bus, out.entries[static_cast<size_t>(SensorId::Lis3dh)], lis, 2,
            LIS3DH_REG_WHO_AM_I, 1, m_lis3dh);
  probe_reg(bus, out.entries[static_cast<size_t>(SensorId::Ina226)], ina, 1,
            INA226_REG_MFG_ID, 2, m_ina226);

  // SCD41: one short command with a CRC-checked reply word; no measurement is started.
  SensorEntry& scd = out.entries[static_cast<size_t>(SensorId::Scd41)];
  scd.addr = SCD41_ADDR;
  scd.state = SensorState::Absent;
  uint8_t word[3] = {0, 0, 0};
  if (bus.read_cmd16 != nullptr &&
      bus.read_cmd16(bus.ctx, SCD41_ADDR, SCD4X_CMD_DATA_READY, word, sizeof(word))) {
    scd.id_value = static_cast<uint16_t>((word[0] << 8) | word[1]);
    scd.state = sensirion_word_ok(word) ? SensorState::Ok : SensorState::Unexpected;
  }
  out.scanned = true;
}

const char* sensor_name(SensorId id) {
  switch (id) {
    case SensorId::Tmp117: return "TMP117";
    case SensorId::Bme68x: return "BME68x";
    case SensorId::Lis3dh: return "LIS3DH";
    case SensorId::Scd41: return "SCD41";
    case SensorId::Ina226: return "INA226";
    default: return "?";
  }
}

const char* sensor_role(SensorId id) {
  switch (id) {
    case SensorId::Tmp117: return "temp_c + battery-temp interlock";
    case SensorId::Bme68x: return "inventory only (not used in control)";
    case SensorId::Lis3dh: return "inventory only (future: enclosure tamper)";
    case SensorId::Scd41: return "inventory only (not a SAANJH node part)";
    case SensorId::Ina226: return "battery V/I for SoC (node build; not on bench)";
    default: return "";
  }
}

const char* state_name(SensorState s) {
  switch (s) {
    case SensorState::Ok: return "ok";
    case SensorState::Unexpected: return "unexpected-id";
    case SensorState::Absent:
    default: return "absent";
  }
}

size_t format_entry(const SensorEntry& e, char* out, size_t cap) {
  if (cap == 0) return 0;
  int n;
  if (e.state == SensorState::Absent) {
    n = snprintf(out, cap, "SENSOR %s @0x%02X absent -> %s", sensor_name(e.id), e.addr,
                 sensor_role(e.id));
  } else {
    n = snprintf(out, cap, "SENSOR %s @0x%02X %s id=0x%04X -> %s", sensor_name(e.id),
                 e.addr, state_name(e.state), e.id_value, sensor_role(e.id));
  }
  if (n < 0) {
    out[0] = '\0';
    return 0;
  }
  return static_cast<size_t>(n) < cap ? static_cast<size_t>(n) : cap - 1;
}

size_t format_ack_list(const Inventory& inv, char* out, size_t cap) {
  if (cap == 0) return 0;
  size_t len = 0;
  auto put = [&](const char* s) {
    while (*s && len + 1 < cap) out[len++] = *s++;
    out[len] = '\0';
  };
  put("I2C ACK:");
  if (inv.ack_count == 0) {
    put(" none");
    return len;
  }
  char tmp[12];
  for (unsigned a = 0x08; a <= 0x77; ++a) {
    if (!inv.acked(static_cast<uint8_t>(a))) continue;
    snprintf(tmp, sizeof(tmp), " 0x%02X", a);
    put(tmp);
  }
  snprintf(tmp, sizeof(tmp), " (%u)", static_cast<unsigned>(inv.ack_count));
  put(tmp);
  return len;
}

}  // namespace sensors
}  // namespace saanjh

#endif  // SAANJH_BENCH_ONE_BOARD || SAANJH_NATIVE_TEST
