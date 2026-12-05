# Data Schemas & Protocol Specifications — SAANJH

**Project:** SAANJH  
**Scope:** Binary LoRa Framing, Gateway SQLite Schema, OpenADR 2.0b XML, Result Schemas & FastAPI OpenAPI

---

## 1. Binary LoRa Frame Schema (`gateway/protocol.py` & `firmware/rak4631_node/src/saanjh_protocol.cpp`)

Every frame is little-endian and capped well under the SF9 32-byte payload budget:

```
Offset    Field      Type      Size (B)  Description
0..1      magic      char[2]   2         Must be b"SJ" (0x53, 0x4A)
2         version    uint8     1         Protocol version (1)
3         msg_type   uint8     1         0x01 = Telemetry, 0x02 = Command, 0x03 = ACK
4..5      node_id    uint16    2         Node identifier (1..65535; e.g., 101, 102, 103)
6..n-3    payload    bytes     var       Message-specific payload
n-2..n-1  crc16      uint16    2         CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF)
```

### Telemetry Payload (11 Bytes; 19-Byte Total Frame)
```
Offset  Field         Type     Size (B)  Description
0..1    seq           uint16   2         Monotonic telemetry sequence counter
2..3    battery_mv    uint16   2         Pack terminal voltage (mV)
4..5    load_w        uint16   2         Measured load power (W)
6       soc_pct       uint8    1         State of charge (0..100%)
7       flags         uint8    1         0x01=ReserveOK, 0x02=OptOut, 0x04=RelayOn, 0x08=Fault
8       temp_c        int8     1         Temperature in °C (-128..127)
9..10   reserved      uint16   2         Reserved (0)
```

### Command Payload (9 Bytes; 17-Byte Total Frame)
```
Offset  Field          Type     Size (B)  Description
0..1    seq            uint16   2         Gateway command sequence number
2..3    command_id     uint16   2         Command identifier for ACK & dedup
4..5    duration_s     uint16   2         Discharge duration (s); clamped in firmware at 3600 s
6..7    power_limit_w  uint16   2         Maximum discharge power limit (W)
8       flags          uint8    1         0x01 = C_DISCHARGE, 0x02 = C_CANCEL
```

### ACK Payload (6 Bytes; 14-Byte Total Frame)
```
Offset  Field       Type    Size (B)  Description
0..1    seq         uint16  2         Echoed command sequence number
2..3    command_id  uint16  2         Targeted command identifier
4       status      uint8   1         0=Accepted, 1=RefusedReserve, 2=RefusedOptOut, 3=Done, 4=Error
5       soc_pct     uint8   1         Node SoC percentage at time of ACK
```

## 2. Gateway SQLite Schema (`gateway/data/gateway.sqlite` — `gateway/service.py`)

Six tables mirror the six CSV logs in `gateway/data/` (`Store`):

```sql
CREATE TABLE IF NOT EXISTS telemetry(
    ts TEXT, node_id INTEGER, seq INTEGER, battery_v REAL, soc_pct REAL,
    load_w REAL, reserve_ok INTEGER, opted_out INTEGER, relay INTEGER, temp_c REAL);

CREATE TABLE IF NOT EXISTS commands(
    ts TEXT, node_id INTEGER, command_id INTEGER, duration_s INTEGER,
    power_w INTEGER, delivered INTEGER, latency_ms REAL, reason TEXT,
    acked INTEGER, status INTEGER);

CREATE TABLE IF NOT EXISTS acks(
    ts TEXT, node_id INTEGER, command_id INTEGER, status INTEGER, soc_pct REAL);

CREATE TABLE IF NOT EXISTS dispatch(
    ts TEXT, grid_load_kw REAL, limit_kw REAL, gap_kw REAL, commanded_kw REAL,
    expected_relief_kw REAL, residual_kw REAL, action TEXT, headline TEXT);

CREATE TABLE IF NOT EXISTS grid(
    ts TEXT, grid_kw REAL, relief_kw REAL, net_kw REAL);

CREATE TABLE IF NOT EXISTS events(
    ts TEXT, kind TEXT, detail TEXT);
```

## 3. Contract Schemas, OpenAPI, OpenADR 2.0b & Replay JSON

- **JSON Schemas (`schemas/*.schema.json`, exported by `simulation/contracts.py`):**
  12 schemas covering `telemetry_v1`, `command_v1`, `ack_v1`, `dispatch_decision_v1`, `gateway_summary_v1`, `results_bundle_v1`, `reliability_v1`, `energy_balance_v1`, `low_income_v1`, `overload_v1`, `robustness_v1`, `calibration_v1`.
- **REST OpenAPI Schema (`docs/openapi.json`, exported by `scripts/export_openapi.py`):** Covers `/api/meta`, `/api/dts`, `/api/fleet`, `/api/dts/{dt_id}/*` (`days`, `band`, `state`, `timeseries`, `forecast`), `/api/events/*`, `/api/households/*`, `/api/reports/monthly`, `/api/protocol/samples`, and `/api/sim/clock`.
- **OpenADR 2.0b XML (`gateway/openadr.py`):** Implements `oadrDistributeEvent`, `oadrCreatedEvent`, and `oadrUpdateReport` payloads with `<!DOCTYPE` / `<!ENTITY` blocking.
- **Static Replay Export (`backend/data/` -> `ui/public/data/`):** Includes `meta.json`, `dts.json`, `fleet.json`, `protocol_samples.json`, and per-DT directories (`days.json`, `day_*.json`, `events.json`, `households.json`, `household_profiles.json`, `reports.json`).
