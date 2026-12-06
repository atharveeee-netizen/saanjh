#pragma once

// Boot-time I2C inventory for the wired bench kit (env:bench1; see BENCH_ONE_BOARD.md).
//
// Pure logic behind a tiny bus interface, so the ID decoding and the scan order are
// unit-tested natively against a fake bus; main_bench.cpp supplies the Wire-backed
// bus. Only the TMP117 has a role in SAANJH control (temp_c and the battery-temperature
// interlock); the other parts are listed so the team can see what is wired, nothing
// more. Nothing here adds bytes to any LoRa frame: the inventory is printed as
// '#'-prefixed console lines, which gateway/lora_driver.SerialDriver skips.

#include <stddef.h>
#include <stdint.h>

#include "config.h"

#if SAANJH_BENCH_ONE_BOARD || defined(SAANJH_NATIVE_TEST)

namespace saanjh {
namespace sensors {

// ID registers and expected values (datasheets).
constexpr uint8_t TMP117_ADDR = 0x48;            // ADD0 -> GND
constexpr uint8_t TMP117_REG_ID = 0x0F;          // device ID, low 12 bits = 0x117
constexpr uint8_t BME68X_ADDR_LO = 0x76;         // SDO -> GND
constexpr uint8_t BME68X_ADDR_HI = 0x77;         // SDO -> VDDIO (breakout default)
constexpr uint8_t BME68X_REG_CHIP_ID = 0xD0;     // 0x61 on BME680 and BME688
constexpr uint8_t LIS3DH_ADDR_LO = 0x18;         // SA0 -> GND (Adafruit default)
constexpr uint8_t LIS3DH_ADDR_HI = 0x19;
constexpr uint8_t LIS3DH_REG_WHO_AM_I = 0x0F;    // 0x33
constexpr uint8_t SCD41_ADDR = 0x62;
constexpr uint16_t SCD4X_CMD_DATA_READY = 0xE4B8;  // get_data_ready_status: legal in
                                                   // idle and periodic mode, 1 ms
constexpr uint8_t INA226_ADDR = 0x40;            // production control path only
constexpr uint8_t INA226_REG_MFG_ID = 0xFE;      // 0x5449 ("TI")

// The bus the scan runs on. Every callback returns false on NACK or short read.
struct I2cBus {
  // Address-only presence check (the Wire bus does a 1-byte read).
  bool (*probe)(void* ctx, uint8_t addr);
  // Write the register pointer `reg`, then read `n` bytes.
  bool (*read_reg)(void* ctx, uint8_t addr, uint8_t reg, uint8_t* buf, size_t n);
  // Sensirion style: write a 16-bit command, wait its execution time, read `n` bytes.
  bool (*read_cmd16)(void* ctx, uint8_t addr, uint16_t cmd, uint8_t* buf, size_t n);
  void* ctx;
};

enum class SensorId : uint8_t { Tmp117 = 0, Bme68x, Lis3dh, Scd41, Ina226, Count };
constexpr size_t SENSOR_COUNT = static_cast<size_t>(SensorId::Count);

enum class SensorState : uint8_t {
  Absent = 0,   // no ACK at any candidate address
  Ok,           // ACK and the ID register (or CRC-checked reply) matched
  Unexpected,   // something ACKs there but the ID does not match (other part?)
};

struct SensorEntry {
  SensorId id = SensorId::Tmp117;
  SensorState state = SensorState::Absent;
  uint8_t addr = 0;       // where found (or first candidate if absent)
  uint16_t id_value = 0;  // raw ID read (Ok / Unexpected)
};

struct Inventory {
  bool scanned = false;
  SensorEntry entries[SENSOR_COUNT];
  uint8_t ack_bitmap[16] = {};  // bit a set => address a ACKed the 1-byte read scan
  uint8_t ack_count = 0;

  const SensorEntry& get(SensorId id) const {
    return entries[static_cast<size_t>(id)];
  }
  bool ok(SensorId id) const { return get(id).state == SensorState::Ok; }
  bool acked(uint8_t addr) const {
    return addr < 128 && (ack_bitmap[addr >> 3] >> (addr & 7)) & 1;
  }
};

// ---- pure ID decoders
bool tmp117_id_ok(uint16_t device_id_reg);  // low 12 bits == 0x117 (top 4 = revision)
bool bme68x_id_ok(uint8_t chip_id);         // 0x61
bool lis3dh_id_ok(uint8_t who_am_i);        // 0x33
bool ina226_id_ok(uint16_t mfg_id);         // 0x5449
// Sensirion CRC-8: poly 0x31, init 0xFF (SCD4x datasheet: 0xBEEF -> 0x92).
uint8_t sensirion_crc8(const uint8_t* data, size_t len);
// One Sensirion reply word: 2 data bytes + CRC.
bool sensirion_word_ok(const uint8_t word[3]);

// Probe the 7-bit address range 0x08..0x77, then each known sensor. Never blocks
// beyond the bus callbacks (SCD41: one 1 ms command).
void scan(const I2cBus& bus, Inventory& out);

const char* sensor_name(SensorId id);
// What the part does in SAANJH (short, for the console).
const char* sensor_role(SensorId id);
const char* state_name(SensorState s);

// "TMP117 @0x48 ok id=0x0117 -> temp_c + battery-temp interlock"; returns length.
size_t format_entry(const SensorEntry& e, char* out, size_t cap);
// "I2C ACK: 0x18 0x48 0x77 (3)" or "I2C ACK: none"; returns length.
size_t format_ack_list(const Inventory& inv, char* out, size_t cap);

}  // namespace sensors
}  // namespace saanjh

#endif  // SAANJH_BENCH_ONE_BOARD || SAANJH_NATIVE_TEST
