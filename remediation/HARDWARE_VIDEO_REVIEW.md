# Teammate hardware video: review

**Source:** Google Drive folder `1vMTiTnrv21iDef4K_7c2Mgttxw87AEsk`, file `VID-20261206-WA0000.mp4`.
- Video: 32 s, 480×864 portrait, H.264.
- Audio: AAC. Steady room noise around −33 dB mean, with no silent gaps. No narration was detected; I could not transcribe it because no speech-to-text tool is available here.

**Method:** I looked at frames every second and at full-resolution close-ups of each board's silkscreen.

## What is in the video

| # | Seen | Identification | Confidence | Evidence |
|---|---|---|---|---|
| 1 | RAK board with a USB-C port, a "RAK4630 LoRa" module, a flat LoRa antenna (RAK P-02xx label) and an antenna tagged "BLE Antenna" | **RAK4631 WisBlock core** (nRF52840 + SX1262) on a compact WisBlock base. The base has USB-C, so it is likely a RAK19007 or RAK19003, **not the RAK5005-O in the BOM**. | High for the core; medium for the base model | 0–3 s |
| 2 | Square breakout: "TMP117 Temperature sensor"; pins INT, SCL, SDA, 3V3, GND; two Qwiic/STEMMA connectors | **TMP117** precision I²C temperature sensor | High | 4–6 s, close-up |
| 3 | "Gravity SCD41 Infrared CO2 Sensor V1.0", I²C | **DFRobot Gravity SCD41** CO₂ sensor | High | 13–15 s |
| 4 | Square breakout; pins VDD?, CSB, GND, 3V3, SDA, SCL; "Gas Sensor … Default ADR …" | Bosch environmental/gas sensor breakout with a CSB pin, most likely **BME680/BME688** (gas, temperature, humidity, pressure) | Medium | 16–19 s |
| 5 | "LIS3DH" breakout with STEMMA QT connectors | **Adafruit LIS3DH** 3-axis accelerometer | High | 20–23 s |
| 6 | Round board; pins SD, WS, SCK, L/R, VDD, GND | **INMP441** I²S MEMS microphone | High | 24–28 s, close-up |
| 7 | Several long thin black cables ending in metal tips | Waterproof temperature probes, likely **DS18B20** or NTC | Medium | 6–12 s |
| 8 | Two lever-terminal blocks (red/blue/grey) splitting power and bus wires | WAGO-style lever connectors | High | 24–31 s |
| 9 | Clear two-compartment plastic box | Enclosure for the sensors | High | 29–31 s |

## Does it match SAANJH's documented node hardware?

The required parts are from `docs/BOM.md` and `docs/HARDWARE.md`.

| SAANJH node part | In the video? |
|---|---|
| RAK4631 WisBlock core (865 MHz) | ✅ Present. Check that it is the 865 MHz (IN865) variant. |
| RAK5005-O base | ❌ A different base appears (USB-C). The pin map in HARDWARE.md (WB_IO1 = GPIO 17 for the relay) must be re-checked for that base. |
| INA226 current/voltage sensor + 0.05 Ω shunt | ❌ Not seen. **This is critical**: the firmware's SoC estimate and the 70% reserve depend on it. |
| SRD-12VDC relay (normally-closed contact = grid) | ❌ Not seen |
| IRLZ44N MOSFET + 10 kΩ gate pull-down | ❌ Not seen |
| 12.8 V LiFePO4 battery + 2 A fuse | ❌ Not seen |
| 12 V "grid" adapter + dummy load | ❌ Not seen |
| Opt-out button, status LEDs | ❌ Not seen |
| CM4 + SX1262 gateway (or a second RAK4631 as USB bridge) | ❌ Not seen |
| 865–867 MHz antenna | ✅ A LoRa antenna is attached |

**Parts in the video that the BOM explicitly excludes.** BOM.md, "What the prototype deliberately does not contain", rules out a CO₂ sensor, a microphone and an accelerometer. Items 3, 5 and 6 are exactly those.

## Verdict

- The video shows an **environmental sensing kit built around a RAK4631**: CO₂, VOC/gas, precision temperature, temperature probes, an accelerometer and a microphone.
- It **does not show any SAANJH control-path hardware**: no current sensing, no relay transfer, no battery, no reserve logic.
- The team reports the kit is **wired** (sensors on a shared I²C bus to the RAK4631 via lever connectors). The clip itself shows no powered run: no LEDs, no serial console, no radio link and no dispatch. The SAANJH firmware does not read these sensors yet.
- It therefore **cannot serve as SAANJH bench evidence**. Showing it as such to judges would contradict the repo's own BOM, and an engineering judge would spot it.
- It may belong to another project, or be a parts kit. Ask the teammate before using it.

## What is usable

- **The RAK4631 core and LoRa antenna are real SAANJH parts.** A slide or video shot can honestly say: "radio core in hand; control-path bench build pending."
- **The TMP117 or the DS18B20 probes could feed the firmware's `temp_c` telemetry field** if the team wants. It is currently a fixed/estimated value.

## To produce real bench evidence

This closes item E-1 in REMEDIATION_PLAN.md.

**Parts to buy (≈ ₹600 + battery):**
- INA226 breakout
- SRD-12VDC-SL-C relay
- IRLZ44N MOSFET
- 10 kΩ and 220 Ω resistors
- flyback diode
- 2 A inline fuse
- 12 V adapter
- 12 V dummy load (lamp or resistor)
- small 12.8 V LiFePO4 pack (or a bench supply set to battery voltages)

Wire it per HARDWARE.md, and adjust the pin map if the base is not a RAK5005-O.

**Then record a 2-minute clip showing:**
1. The serial console boot line `INA226=ok mv=… soc=…`.
2. The gateway (second RAK4631 as USB bridge, `--transport serial`) sending a signed discharge command. The relay clicks and the load moves to battery, while the INA226 shows current.
3. Lowering the pack voltage (bench supply) to below 70% SoC: the node refuses or stops with `ACK_REFUSED_RESERVE` and the relay drops back to grid.
4. Pressing the opt-out button: `ACK_REFUSED_OPT_OUT`.
5. Killing the gateway: after the heartbeat timeout (180 s) the node falls back to grid.
6. RSSI/SNR printed in the gateway log.

Each step maps to a firmware unit test, so the clip is direct hardware confirmation of tested behaviour.
