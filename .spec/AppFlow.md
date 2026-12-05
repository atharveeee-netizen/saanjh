# Application Flow & State Machine — SAANJH

**Project:** SAANJH  
**Scope:** Node Firmware State Machine, Gateway Dispatch Loop, SQLite Backup Flow, and Replay UI

---

## 1. Node Firmware State Machine (`firmware/rak4631_node/src/node_controller.cpp` & `main.cpp`)

```mermaid
stateDiagram-v2
    [*] --> Init: Power On / Reset (Relay NC = Grid)
    Init --> LoadConsent: Mount LittleFS (/saanjh.cfg + CRC-16)
    LoadConsent --> Idle: Participating (valid config or first boot)
    LoadConsent --> OptedOut: Opted out flag set OR corrupt config (fail safe)

    Idle --> Discharging: Discharge Cmd (SoC > 70%, Sensor OK, Not Opted Out, cmd > 0 W & > 0 s <= 3600 s)
    Discharging --> Discharging: Retransmit of active command_id (re-ACK, deadline unchanged)
    Discharging --> Idle: Timer Expired (Completed) -> Relay OFF
    Discharging --> Idle: Cancel Cmd (C_CANCEL) -> Relay OFF
    Discharging --> Idle: SoC <= 70.0% (ReserveStop) -> Relay OFF
    Discharging --> Idle: INA226 Sensor Fault (FaultStop) -> Relay OFF
    Discharging --> OptedOut: 1.5s Button Hold -> Persist LittleFS & Relay OFF

    Idle --> OptedOut: 1.5s Button Hold -> Persist LittleFS
    OptedOut --> Idle: 1.5s Button Hold -> Clear Opt-Out & Persist
```

## 2. Gateway Service Loop (`gateway/service.py`)

1. **Telemetry Cycle (`10 s` node heartbeat / `0.2 s` live poll):** Decode `SJ` binary LoRa frames, verify CRC-16/CCITT-FALSE, update `NodeRegistry` snapshot (`last_seq`, packet-loss gaps, voltage, power, SoC, flags, temp), and insert into SQLite + CSV.
2. **ACK & Expiry Watchdog:** Match incoming `ACK` (`accepted`, `refused_reserve`, `refused_opt_out`, `done`, `error`) to pending commands and compute RTT latency; expire unacknowledged commands after `90 s` (`C_CANCEL`) and mark silent nodes offline after `30 s` stale timeout.
3. **Dispatch Cycle (`15 min` = `900 s`):** Run `GatewayDispatcher.plan()` (comparing DT load against `95%` of `rating_kw`, ranking online participating nodes with `soc > 70.1%` least-discharged first, capped at energy sustainable over `duration_s` and node load/rating), then enforce `SafetySupervisor.filter_commands()` before transmitting commands.
4. **Persistence & Evidence Summary:** Log rows across 6 tables (`telemetry`, `commands`, `acks`, `dispatch`, `grid`, `events`) in `gateway/data/gateway.sqlite` + `gateway/data/*.csv`, write atomic `live_summary.json` (in live mode) or `replay_summary.json` (in replay mode), and verify `assert_safe_summary()`.
5. **Disaster Recovery (`gateway/backup.py`):** Online SQLite backup (`Connection.backup`), `PRAGMA integrity_check`, and atomic `os.replace()` restore.

## 3. API & Replay Operator Flow (`backend/main.py` -> `ui/`)

1. Static mode reads synced JSON bundles (`ui/public/data/`) directly; API mode queries FastAPI (`/api/dts/{dt_id}/state`, `/timeseries`, `/forecast`, `/band`, `/events`, `/fleet`, `/households`, `/reports/monthly`, `/sim/clock`).
2. Duty engineers scrub the 15-min replay clock, inspect feeder/transformer loading on the SLD, approve/modify/cancel shortfall plans, compare DFPO sub-division portfolios, test first-order storage/relay trade-offs in `WhatIf`, and switch seamlessly to mobile Operator (`OperatorApp`) or feature-phone USSD (`*123#`).
