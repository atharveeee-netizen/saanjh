// Boot-time I2C inventory: ID decoders and the scan against a fake bus.
#include <string.h>

#include <unity.h>

#include "sensor_scan.h"

using namespace saanjh::sensors;

namespace {

// A fake I2C bus: per-address register maps, enough for the scan.
struct FakeDevice {
  uint8_t addr;
  uint8_t reg;           // ID register
  uint8_t data[3];       // bytes returned for that register / command
  size_t len;
};

struct FakeBus {
  FakeDevice devs[8];
  size_t n = 0;
  bool scd41 = false;
  uint8_t scd_word[3] = {0, 0, 0};
  unsigned cmd_calls = 0;

  void add(uint8_t addr, uint8_t reg, uint16_t value, size_t len) {
    FakeDevice& d = devs[n++];
    d.addr = addr;
    d.reg = reg;
    d.len = len;
    if (len == 2) {
      d.data[0] = static_cast<uint8_t>(value >> 8);
      d.data[1] = static_cast<uint8_t>(value & 0xFF);
    } else {
      d.data[0] = static_cast<uint8_t>(value);
    }
  }
  const FakeDevice* find(uint8_t addr) const {
    for (size_t i = 0; i < n; ++i) {
      if (devs[i].addr == addr) return &devs[i];
    }
    return nullptr;
  }
};

bool fb_probe(void* ctx, uint8_t addr) {
  return static_cast<FakeBus*>(ctx)->find(addr) != nullptr;
}

bool fb_read_reg(void* ctx, uint8_t addr, uint8_t reg, uint8_t* buf, size_t n) {
  const FakeDevice* d = static_cast<FakeBus*>(ctx)->find(addr);
  if (d == nullptr) return false;
  if (reg != d->reg) {
    memset(buf, 0, n);  // ACKs, but not the register this fake knows
    return true;
  }
  for (size_t i = 0; i < n; ++i) buf[i] = i < d->len ? d->data[i] : 0;
  return true;
}

bool fb_read_cmd16(void* ctx, uint8_t addr, uint16_t cmd, uint8_t* buf, size_t n) {
  FakeBus* b = static_cast<FakeBus*>(ctx);
  ++b->cmd_calls;
  if (!b->scd41 || addr != SCD41_ADDR || cmd != SCD4X_CMD_DATA_READY || n != 3) return false;
  memcpy(buf, b->scd_word, 3);
  return true;
}

I2cBus bus_of(FakeBus& fb) { return I2cBus{fb_probe, fb_read_reg, fb_read_cmd16, &fb}; }

}  // namespace

void test_scan_id_decoders() {
  TEST_ASSERT_TRUE(tmp117_id_ok(0x0117));
  TEST_ASSERT_TRUE(tmp117_id_ok(0x1117));   // revision nibble ignored
  TEST_ASSERT_FALSE(tmp117_id_ok(0x0116));
  TEST_ASSERT_TRUE(bme68x_id_ok(0x61));
  TEST_ASSERT_FALSE(bme68x_id_ok(0x60));    // BME280
  TEST_ASSERT_TRUE(lis3dh_id_ok(0x33));
  TEST_ASSERT_FALSE(lis3dh_id_ok(0x32));
  TEST_ASSERT_TRUE(ina226_id_ok(0x5449));
  TEST_ASSERT_FALSE(ina226_id_ok(0x4954));
  // Sensirion CRC-8 check value from the SCD4x datasheet: 0xBEEF -> 0x92.
  const uint8_t beef[3] = {0xBE, 0xEF, 0x92};
  TEST_ASSERT_EQUAL_HEX8(0x92, sensirion_crc8(beef, 2));
  TEST_ASSERT_TRUE(sensirion_word_ok(beef));
  const uint8_t bad[3] = {0xBE, 0xEF, 0x93};
  TEST_ASSERT_FALSE(sensirion_word_ok(bad));
}

void test_scan_full_wired_kit() {
  FakeBus fb;
  fb.add(TMP117_ADDR, TMP117_REG_ID, 0x0117, 2);
  fb.add(BME68X_ADDR_LO, BME68X_REG_CHIP_ID, 0x61, 1);   // SDO low on this breakout
  fb.add(LIS3DH_ADDR_HI, LIS3DH_REG_WHO_AM_I, 0x33, 1);
  fb.scd41 = true;
  fb.scd_word[0] = 0x80;
  fb.scd_word[1] = 0x06;
  fb.scd_word[2] = sensirion_crc8(fb.scd_word, 2);
  Inventory inv;
  scan(bus_of(fb), inv);
  TEST_ASSERT_TRUE(inv.scanned);
  TEST_ASSERT_TRUE(inv.ok(SensorId::Tmp117));
  TEST_ASSERT_TRUE(inv.ok(SensorId::Bme68x));
  TEST_ASSERT_EQUAL_HEX8(BME68X_ADDR_LO, inv.get(SensorId::Bme68x).addr);
  TEST_ASSERT_TRUE(inv.ok(SensorId::Lis3dh));
  TEST_ASSERT_EQUAL_HEX8(LIS3DH_ADDR_HI, inv.get(SensorId::Lis3dh).addr);
  TEST_ASSERT_TRUE(inv.ok(SensorId::Scd41));
  TEST_ASSERT_EQUAL(SensorState::Absent, inv.get(SensorId::Ina226).state);
  TEST_ASSERT_EQUAL_UINT8(3, inv.ack_count);  // fake SCD41 does not answer bare reads
  TEST_ASSERT_TRUE(inv.acked(0x48));
  TEST_ASSERT_FALSE(inv.acked(0x40));
  TEST_ASSERT_EQUAL_UINT32(1, fb.cmd_calls);  // one SCD41 command, nothing else

  char line[128];
  format_ack_list(inv, line, sizeof(line));
  TEST_ASSERT_EQUAL_STRING("I2C ACK: 0x19 0x48 0x76 (3)", line);
  format_entry(inv.get(SensorId::Tmp117), line, sizeof(line));
  TEST_ASSERT_EQUAL_STRING("SENSOR TMP117 @0x48 ok id=0x0117 -> temp_c + battery-temp interlock",
                           line);
  format_entry(inv.get(SensorId::Ina226), line, sizeof(line));
  TEST_ASSERT_EQUAL_STRING(
      "SENSOR INA226 @0x40 absent -> battery V/I for SoC (node build; not on bench)", line);
}

void test_scan_empty_bus_and_wrong_ids() {
  FakeBus empty;
  Inventory inv;
  scan(bus_of(empty), inv);
  for (size_t i = 0; i < SENSOR_COUNT; ++i) {
    TEST_ASSERT_EQUAL(SensorState::Absent, inv.entries[i].state);
  }
  TEST_ASSERT_EQUAL_UINT8(0, inv.ack_count);

  FakeBus fb;
  fb.add(BME68X_ADDR_HI, BME68X_REG_CHIP_ID, 0x60, 1);  // a BME280 at 0x77
  fb.add(TMP117_ADDR, TMP117_REG_ID, 0x0000, 2);         // something else at 0x48
  fb.scd41 = true;
  fb.scd_word[0] = 0x80;
  fb.scd_word[1] = 0x06;
  fb.scd_word[2] = 0x00;                                 // CRC wrong
  scan(bus_of(fb), inv);
  TEST_ASSERT_EQUAL(SensorState::Unexpected, inv.get(SensorId::Bme68x).state);
  TEST_ASSERT_EQUAL_HEX16(0x60, inv.get(SensorId::Bme68x).id_value);
  TEST_ASSERT_EQUAL(SensorState::Unexpected, inv.get(SensorId::Tmp117).state);
  TEST_ASSERT_FALSE(inv.ok(SensorId::Tmp117));
  TEST_ASSERT_EQUAL(SensorState::Unexpected, inv.get(SensorId::Scd41).state);
  char line[128];
  format_entry(inv.get(SensorId::Bme68x), line, sizeof(line));
  TEST_ASSERT_EQUAL_STRING(
      "SENSOR BME68x @0x77 unexpected-id id=0x0060 -> inventory only (not used in control)",
      line);
  // Truncation stays NUL-terminated.
  char tiny[8];
  TEST_ASSERT_EQUAL_UINT32(7, format_entry(inv.get(SensorId::Bme68x), tiny, sizeof(tiny)));
  TEST_ASSERT_EQUAL_STRING("SENSOR ", tiny);
}
