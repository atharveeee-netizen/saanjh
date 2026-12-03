# SAANJH Operations Runbook

**Scope:** routine checks, SQLite backup/restore drills, log locations, health endpoints, and container deployment for the CM4 DT gateway, FastAPI replay server, and Streamlit evidence console.

---

## 1. Service & log locations

| Component | Entry command | Primary files & logs |
|---|---|---|
| **DT Gateway (replay)** | `python -m gateway.service --mode replay --nodes 3 --hours 6 --duration-min 45 --packet-loss 0.02` | `gateway/data/gateway.sqlite`, `telemetry.csv`, `commands.csv`, `acks.csv`, `dispatch.csv`, `grid.csv`, `events.csv`, `replay_summary.json` |
| **DT Gateway (live)** | `python -m gateway.service --mode live --transport spi` | Same directory (`gateway/data/`); writes `live_summary.json` every 10 s (`session_open: true` while running, `false` on clean shutdown) |
| **Evidence Console (Streamlit)** | `streamlit run dashboard/app.py --server.port 8501` | Reads `simulation/results/*.json` + `gateway/data/live_summary.json` (or falls back to `replay_summary.json`) |
| **Replay API (FastAPI)** | `uvicorn backend.main:app --port 8000` | Serves `backend/data/`; OpenAPI schema in `docs/openapi.json` |
| **React Operator UI** | `cd ui && npm run dev` (or static `dist/`) | Synced from `backend/data/` via `python scripts/sync_ui_data.py` |

## 2. Health checks

| Target | Command / URL | Expected response |
|---|---|---|
| Streamlit console | `GET http://localhost:8501/_stcore/health` | HTTP `200 OK` |
| FastAPI replay API | `GET http://localhost:8000/api/meta` | HTTP `200 OK` with `"annual"` & `"label"` keys |
| Gateway live summary | Inspect `gateway/data/live_summary.json` | `reserve_breaches == 0`, `soc_min_pct >= 70.0`, timestamp age < 30 s while live |
| Data contracts & docs | `python scripts/run_all.py --quick` | Exits `0` (`All requested stages completed.`) |

## 3. Daily checks (pilot / bench operations)

1. Confirm `gateway/data/live_summary.json` (or `replay_summary.json` in demo mode) shows `reserve_breaches == 0` and `soc_min_pct >= 70.0`.
2. Check packet success rate and stale-node flags in Tab 6 (`6 · HIL gateway`) of the Streamlit console.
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
| Node stops responding on LoRa | Check `online` and `last_seen` in Tab 6; check `SAANJH_RADIO_BACKEND` and antenna/SPI pins (`docs/HARDWARE.md`) | Node expires active command within `<=3600 s` and stays on grid (NC relay) |
| `PRAGMA integrity_check` fails on `gateway.sqlite` | Do not overwrite good backups | Restore most recent verified backup with `gateway.backup restore` and log incident |
| Backhaul 4G drops during evening peak | Check DT gateway local logs | Gateway continues local dispatch autonomously; sync logs when link returns |

## 7. Container deployment (API + Streamlit console)

A reproducible container setup is provided in `Dockerfile` and `docker-compose.yml` (Tier 2):

```bash
docker compose config          # validate service YAML
docker compose up --build      # starts api (:8000) and dashboard (:8501)
```

* `api` runs `uvicorn backend.main:app --host 0.0.0.0 --port 8000` with health check on `/api/meta`.
* `dashboard` runs `streamlit run dashboard/app.py --server.port 8501 --server.address 0.0.0.0` with health check on `/_stcore/health`.
* Simulation and data directories are mounted read-only where runtime writes are not required.
