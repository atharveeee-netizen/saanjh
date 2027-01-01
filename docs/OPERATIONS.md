# SAANJH Operations Runbook

**Scope:** routine checks, SQLite backup/restore drills, log locations, health endpoints, and container deployment for the CM4 DT gateway, FastAPI replay server, and Streamlit evidence console.

---

## 1. Service & log locations

| Component | Entry command | Primary files & logs |
|---|---|---|
| **DT Gateway (replay)** | `python -m gateway.service --mode replay --nodes 3 --hours 6 --duration-min 45 --packet-loss 0.02` | `gateway/data/gateway.sqlite`, `telemetry.csv`, `commands.csv`, `acks.csv`, `dispatch.csv`, `grid.csv`, `events.csv`, `replay_summary.json` |
| **DT Gateway (live)** | `SAANJH_LORA_KEY=<hex> python -m gateway.service --mode live --transport spi` (refuses to start without a key unless `--insecure-dev`) | Same directory (`gateway/data/`); writes `live_summary.json` every 10 s (`session_open: true` while running, `false` on clean shutdown) |
| **Evidence Console (Streamlit)** | `streamlit run dashboard/app.py --server.port 8501` | Reads `simulation/results/*.json` + `gateway/data/live_summary.json` (or falls back to `replay_summary.json`) |
| **Replay API (FastAPI)** | `SAANJH_API_TOKEN="tok:Name,..." uvicorn backend.main:app --port 8000` (write routes need a bearer token; `SAANJH_API_INSECURE_DEV=1` for a local demo only) | Serves `backend/data/`; OpenAPI schema in `docs/openapi.json` |
| **React Operator UI** | `python scripts/sync_ui_data.py`, then `cd ui && npm run dev` (or `npm run build` for the static `dist/` with the offline operator app) | Synced from `backend/data/` via `python scripts/sync_ui_data.py` |

## 2. Health checks

| Target | Command / URL | Expected response |
|---|---|---|
| Streamlit console | `GET http://localhost:8501/_stcore/health` | HTTP `200 OK` |
| FastAPI replay API | `GET http://localhost:8000/api/meta` | HTTP `200 OK` with `"annual"` & `"label"` keys |
| Gateway live summary | Inspect `gateway/data/live_summary.json` | `reserve_breaches == 0`, `soc_min_pct >= 70.0`, timestamp age < 30 s while live |
| Data contracts & docs | `python scripts/run_all.py --quick` | Exits `0` (`All requested stages completed.`) |

## 3. Daily checks (pilot / bench operations)

1. Confirm `gateway/data/live_summary.json` (or `replay_summary.json` in demo mode) shows `reserve_breaches == 0` and `soc_min_pct >= 70.0`.
2. Check packet success rate and stale-node flags in tab 6 (`6 · Gateway replay (seeded, no hardware)`, or the live view when `live_summary.json` exists) of the Streamlit console.
3. Verify free disk space on the CM4 root/data partition (`df -h`) before rolling log rotation.
4. Run `python -m gateway.backup verify --path gateway/data/gateway.sqlite` to catch silent SD-card corruption early.

## 4. Backup schedule and retention

| Artefact | Frequency | Retention | Storage & verification |
|---|---|---|---|
| `gateway/data/gateway.sqlite` | Daily after evening window (`23:30 IST`) | 12 months raw on gateway/archive; aggregate sums thereafter (`docs/SECURITY.md`) | `python -m gateway.backup backup --src gateway/data/gateway.sqlite --dst backups/gateway_$(date +%F).sqlite` |
| `gateway/data/*.csv` | Rotated monthly | 12 months raw (anonymised after audit) | Compress (`gzip`) after verifying matching SQLite backup |
| `live_summary.json` | Rewritten atomically every 10 s during run | Latest snapshot + daily archive | Preserved across sudden power loss |

## 5. Restore drill procedure

Run quarterly (and before any major gateway software update):

```bash
# 1. Create a verified backup
python -m gateway.backup backup \
  --src gateway/data/gateway.sqlite \
  --dst gateway/data/backups/drill.sqlite

# 2. Verify integrity of the backup copy
python -m gateway.backup verify --path gateway/data/backups/drill.sqlite

# 3. Restore to a staging path first, then verify row counts
python -m gateway.backup restore \
  --backup gateway/data/backups/drill.sqlite \
  --dst gateway/data/gateway.restored.sqlite
python -m gateway.backup verify --path gateway/data/gateway.restored.sqlite
```

`gateway/backup.py` uses SQLite's online `backup()` API, runs `PRAGMA integrity_check`, and swaps the target file via `os.replace()` only after the staged file passes verification.

## 6. Incident response quick reference

| Symptom | First check | Safe action |
|---|---|---|
| Streamlit console shows `Replay` instead of `Live` | Check if `gateway/data/live_summary.json` exists and if `gateway.service --mode live` is running | Never alter badge labels; inspect gateway stdout/stderr logs |
| Node stops responding on LoRa | Check `online` and `last_seen` in Tab 6; check `SAANJH_RADIO_BACKEND` and antenna/SPI pins (`docs/HARDWARE.md`) | Node falls back to grid after the 180 s gateway heartbeat timeout, or at command expiry, whichever is first (NC relay) |
| `PRAGMA integrity_check` fails on `gateway.sqlite` | Do not overwrite good backups | Restore most recent verified backup with `gateway.backup restore` and log incident |
| Backhaul 4G drops during evening peak | Check DT gateway local logs | Gateway continues local dispatch autonomously; sync logs when link returns |

## 7. Container deployment (API + Streamlit console)

A reproducible container setup is provided in `Dockerfile` and `docker-compose.yml`:

```bash
docker compose config          # validate service YAML
docker compose up --build      # starts api (:8000) and dashboard (:8501)
```

* `api` runs `uvicorn backend.main:app --host 0.0.0.0 --port 8000` inside the container, published on `127.0.0.1:8000` only, with a health check on `/api/meta`. Pass `SAANJH_API_TOKEN` from the host; it is never committed.
* `dashboard` runs Streamlit on `127.0.0.1:8501` only, with a health check on `/_stcore/health`. Put a TLS reverse proxy in front to expose either service.
* Simulation and data directories are mounted read-only where runtime writes are not required.

## 8. Operating model: from SLDC instruction to per-DT caps

This section describes how SAANJH would sit inside a DISCOM's real shortfall procedure.
None of it has been run with a DISCOM. Every step that depends on a DISCOM or a meter
vendor is marked **unproven**.

### 8.1 Today's practice

1. When the state is short, the SLDC (or an area load despatch centre, ALDC) instructs
   the DISCOM to cut a number of MW for a time window.
2. The DISCOM meets the instruction by **opening whole 11 kV feeders at the 33/11 kV
   substation**, in rotation. Every DT on those feeders goes dead, and every home on them
   loses everything.

### 8.2 What SAANJH requires instead

SAANJH can only act if the DISCOM **keeps the 11 kV feeder energised and trims load per
DT**:

1. **Intake.** The operator enters the SLDC/ALDC instruction (feeder, MW, window) in the
   console (`#/fleet`, "SLDC / ALDC instruction intake" below the transformer list). The console splits the MW
   into per-DT cuts in proportion to each DT's forecast P50 load at the peak hour of the
   window (cap = forecast − cut), and exports the caps as CSV. With "whole feeder open"
   ticked, every DT goes to 0 kW and the batteries are locked out. This is decision support, not dispatch.
2. **Enforcement through the meter head-end (HES).** Each DT gateway turns its cap into
   an essential band (1,000 → 750 → 500 W) for the homes that need capping. The DISCOM's
   HES pushes the band to the meters. SAANJH never talks to the meters directly.
3. **Battery and relays.** The DT battery and any enrolled inverter relays fill the gap,
   so fewer homes are capped.
4. **Verification.** The console shows the per-event household list (CSV) and monthly
   SAIFI/SAIDI reports (`#/reports`), so the DISCOM can check who was affected.

The simulation reports both operating regimes:

* **Regime A, DT-level allocation (the SAANJH case).** The feeder stays on and each DT
  gets a cap. This is the headline.
* **Regime B, 11 kV feeder opening (today's practice).** Every shortfall event opens the
  whole 11 kV feeder (feeder-open share 1.0). The DT is dead, so the band cannot act and
  the community battery is locked out (anti-islanding). No DT-level scheme, SAANJH
  included, can help during those hours. Homes with their own inverter ride through, but
  they do so under every policy, so SAANJH's gain over the baselines in regime B is zero.
  Intermediate feeder-open shares appear only in the sensitivity sweep.

A later study asks what changes if the transformer may run as an island while its feeder is open. It was added after
the submission, is off by default, and needs a protection study and approval first: [`ISLANDING.md`](ISLANDING.md).

See the generated results blocks in the [README](../README.md) and
[`WRITEUP.md`](WRITEUP.md).

### 8.3 Safety and engineering conditions

| Condition | What it means | Status |
|---|---|---|
| **Battery anti-islanding lockout** | When the 11 kV feeder or the DT is de-energised, the DT battery inverter must stop and must not back-feed the LT network. Line crews must be able to treat a dead feeder as dead. CEA's connectivity standards for distributed generation require the resource to stop energising a faulted or de-energised circuit. | Modelled: the battery is locked out during feeder-open events. Hardware: the inverter's certified anti-islanding function. Not tested. Source: [CEA, connectivity of distributed generation resources](https://cea.nic.in/regulations-category/connectivity-of-distributed-generation-resources/?lang=en) |
| **Protection coordination study** | A 40 kW battery inverter adds fault current on the LT side. Its contribution must be checked against the LT fuses and MCCBs, and against the 11 kV drop-out (DO) fuse on the DT, so that faults still clear selectively. | **Not done.** Open item for a licensed protection engineer. |
| **IS 16444 load limit is trip-and-reconnect** | A smart meter enforces a load limit by opening its supply contactor when the load stays above the limit past a grace time, then reconnecting after a delay. It is not a soft cap. The household loses everything until reconnection. | Modelled: trip, a reconnect delay and a random stagger (`config/saanjh.yaml`, `meter_trip`). Trips count as outage time. The real timings depend on the meter make and the AMISP configuration. Source: [CEA smart meter technical specification (remote connect/disconnect/load control as per IS 16444 Part 1)](https://cea.nic.in/old/reports/others/god/dpt/Tech.%20Specification%20of%20Smart%20Meters-%201-Ph%20and%203%20Ph%20-%20Feb%202020.pdf) |
| **HES mass-command latency** | Pushing a new band to 200–250 meters on a DT has to finish well inside a 15-minute dispatch block. Target: ≤ 15 minutes end to end. | **Unproven.** The AMISP must demonstrate it on at least 200 meters (open item). |
| **Cold-load pickup** | When the event ends, releasing every cap at once lets heaters, ACs, pumps and fridges start together and can overload the DT. Releases must be staggered. | Modelled: staggered relay re-closing, appliance rebound and meter reconnects (`release_stagger_steps`, `rebound_stagger_steps`, `reconnect_stagger_min`). No field data supports the stagger sizes. |
| **CEA DT loading norms** | CEA's advisory for DISCOMs: DT loading above 80% means monitor and plan augmentation; above 90% means augment immediately. | The dispatcher keeps the DT at or below 90%. The console marks the 80% and 90% bands on the loading chart. Source: [CEA advisory, CEA-GO-16/10/2025](https://cea.nic.in/api/dashboardReports/view-pdf/hi/09e0d802-727f-4e48-bbf0-636925b92d6b) |
| **Part-2 (CT-operated) meters** | Larger three-phase consumers have CT-operated smart meters (IS 16444 Part 2). These meters have no supply contactor, so they cannot enforce a band. | Such consumers cannot be capped through the meter. They need a separate DR arrangement. Not modelled. |

### 8.4 Who does what

| Role | Responsibility |
|---|---|
| SLDC / ALDC | Issues the MW instruction and window |
| DISCOM sub-division (SDO/JE) | Enters the instruction, approves the per-DT plan (named approval in the console), keeps the feeder on |
| AMISP / HES operator | Pushes band profiles to meters; reports per-meter acknowledgement and latency |
| SAANJH DT gateway | Plans per DT, dispatches the battery and relays, logs every decision |
| Local operator (SHG member) | Enrolment with consent, complaints, the household list for each event |

