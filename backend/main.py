"""SAANJH API: serves simulation outputs in replay mode.

    uvicorn backend.main:app --reload --port 8000

A simulated clock walks through a chosen day, so the console behaves like a live control
room. Data comes from backend/data/ (built by ``python backend/export.py`` from the
simulation results). Every value is SIMULATED on inputs calibrated to real data; see
docs/DATA_SOURCES.md. Operator actions are kept in memory for the life of the process.

Authentication: every state-changing route (approve / modify / cancel an event, set the
simulated clock) needs ``Authorization: Bearer <token>``. Tokens come from the
environment, never from the request body:

    SAANJH_API_TOKEN="tok-abc:Asha (SDO Lucknow),tok-def:Ravi (JE)"

Each comma-separated entry is ``token`` or ``token:Operator name``; the operator name
written to the decision log is the one configured for the token. With no token
configured the write routes answer 503. ``SAANJH_API_INSECURE_DEV=1`` allows
unauthenticated writes for a local demo only (logged as "local demo (insecure dev)"),
and only while NO token is configured: with tokens set, a missing or wrong token is
401 whatever ``SAANJH_API_INSECURE_DEV`` says.

Bounds: POST bodies are capped at 1 MB (413), an operator-sync item's payload at 16 KB
serialized (422), the operator inbox at 10 000 items (507 when full), ``exclude_homes``
at 300 household IDs and notes at 500 characters (422). An event can be approved only
from ``planned`` or ``modified``; approving it again is 409 ("already approved by X").
Read-only GET routes stay open. CORS allows only the configured origins, GET/POST, and
the Authorization/Content-Type headers.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, StringConstraints, field_validator

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DATA_ROOT = Path(DATA).resolve()
IST = "+05:30"
IST_TZ = timezone(timedelta(hours=5, minutes=30))
_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_HH_ID_RE = re.compile(r"^HH-([A-Za-z0-9]+)-[A-Za-z0-9_-]+$")
_CLOCK_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

_DEFAULT_CORS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
_cors_env = os.environ.get("SAANJH_CORS_ORIGINS", "").strip()
CORS_ORIGINS = [o.strip() for o in _cors_env.split(",") if o.strip()] if _cors_env else _DEFAULT_CORS


def _load(*parts):
    for p in parts:
        if not p or p in (".", "..") or not _SAFE_SEGMENT_RE.match(p):
            raise HTTPException(400, "Invalid resource path")
    target = (DATA_ROOT / Path(*parts)).resolve()
    if not target.is_relative_to(DATA_ROOT):
        raise HTTPException(400, "Invalid resource path")
    if not target.exists():
        raise HTTPException(404, f"No data at {'/'.join(parts)}. Run: python backend/export.py")
    with open(target, "r", encoding="utf-8") as f:
        return json.load(f)


app = FastAPI(
    title="SAANJH API",
    version="1.0.0",
    description="Essential-supply layer for distribution transformers. Replay of simulated operations.",
)
MAX_BODY_BYTES = 1_000_000
MAX_SYNC_ITEMS = 500
MAX_SYNC_PAYLOAD_BYTES = 16_384
MAX_OPERATOR_INBOX = 10_000
MAX_MEDIA_BYTES = 900_000          # one consent recording or nameplate photo (under the 1 MB body cap)
MAX_MEDIA_ITEMS = 2_000
MEDIA_TYPES = ("audio/", "image/")
MAX_EXCLUDE_HOMES = 300
MAX_NOTE_CHARS = 500


class BodyLimitMiddleware:
    """Reject request bodies over ``MAX_BODY_BYTES`` with 413 before parsing them.

    Checks Content-Length, and also counts streamed (chunked) bodies while buffering
    them, so a missing or false Content-Length cannot get past the limit.
    """

    def __init__(self, app, limit=MAX_BODY_BYTES):
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") not in ("POST", "PUT", "PATCH"):
            return await self.app(scope, receive, send)
        for name, value in scope.get("headers", []):
            if name == b"content-length":
                try:
                    if int(value) > self.limit:
                        return await self._reject(send)
                except ValueError:
                    return await self._reject(send, 400, b'{"detail":"Bad Content-Length"}')
        chunks, size, more = [], 0, True
        while more:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            body = msg.get("body", b"")
            size += len(body)
            if size > self.limit:
                return await self._reject(send)
            chunks.append(body)
            more = msg.get("more_body", False)
        buffered = {"type": "http.request", "body": b"".join(chunks), "more_body": False}
        sent = False

        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return buffered
            return await receive()

        return await self.app(scope, replay, send)

    async def _reject(self, send, status=413, body=None):
        body = body or (b'{"detail":"Request body too large (max %d bytes)"}' % self.limit)
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


app.add_middleware(BodyLimitMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=False,
                   allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])

TOKEN_ENV = "SAANJH_API_TOKEN"
INSECURE_ENV = "SAANJH_API_INSECURE_DEV"
DEFAULT_OPERATOR = "SDO duty engineer"
_bearer = HTTPBearer(auto_error=False, description="Operator token from SAANJH_API_TOKEN")


def _configured_tokens() -> dict[str, str]:
    """Parse SAANJH_API_TOKEN (read per request so a restart is not needed in tests)."""
    tokens = {}
    for item in os.environ.get(TOKEN_ENV, "").split(","):
        item = item.strip()
        if not item:
            continue
        token, _, name = item.partition(":")
        if token.strip():
            tokens[token.strip()] = name.strip() or DEFAULT_OPERATOR
    return tokens


def require_operator(creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)) -> str:
    """Authenticate a state-changing request and return the operator identity.

    ``SAANJH_API_INSECURE_DEV=1`` only applies when no token is configured; it never
    overrides configured tokens.
    """
    tokens = _configured_tokens()
    if creds is not None and creds.scheme.lower() == "bearer":
        for token, name in tokens.items():
            if secrets.compare_digest(creds.credentials.encode(), token.encode()):
                return name
    if not tokens and os.environ.get(INSECURE_ENV) == "1":
        return "local demo (insecure dev)"
    if not tokens:
        raise HTTPException(503, f"Write API disabled: set {TOKEN_ENV} (or {INSECURE_ENV}=1 "
                                 f"for a local demo).")
    raise HTTPException(401, "Missing or invalid bearer token",
                        headers={"WWW-Authenticate": "Bearer"})


class DT(BaseModel):
    id: str
    name: str
    location_label: str
    rating_kva: float
    homes: int
    homes_by_segment: dict[str, int]
    lt_feeders: int
    feeder_11kv: str
    circle: str
    division: str
    subdivision: str
    scenario: str
    label: str


class PhaseReading(BaseModel):
    r: float
    y: float
    b: float


class DTState(BaseModel):
    dt_id: str
    at: str
    block: int
    loading_pct: float
    net_kw: float
    phase_current_a: PhaseReading
    tail_voltage_v: Optional[float]
    battery_soc_pct: Optional[float]
    battery_kw: float = Field(description="+ discharge, - charge")
    homes_total: int
    homes_on_band: int
    homes_shed: int
    active_event_id: Optional[str]
    supply_limit_kw: Optional[float]
    data_age_min: int


class ClockSetting(BaseModel):
    dt_id: Optional[str] = None
    date: Optional[str] = None
    speed: float = Field(60.0, gt=0, le=36000, description="simulated minutes per real minute")
    start_time: str = "17:00"

    @field_validator("start_time")
    @classmethod
    def _check_start_time(cls, v: str) -> str:
        if not _CLOCK_TIME_RE.match(v or ""):
            raise ValueError("start_time must be HH:MM (00:00..23:59)")
        return v

    @field_validator("date")
    @classmethod
    def _check_date(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            datetime.strptime(v, "%Y-%m-%d")
        return v


HouseholdId = Annotated[str, StringConstraints(pattern=r"^HH-[A-Za-z0-9]+-[A-Za-z0-9_-]+$",
                                                max_length=64)]


class EventModify(BaseModel):
    battery_reserve_kwh: Optional[float] = Field(None, ge=0, le=500)
    band_floor_w: Optional[Literal[500, 750, 1000]] = None
    exclude_homes: list[HouseholdId] = Field(default_factory=list, max_length=MAX_EXCLUDE_HOMES)
    note: str = Field("", max_length=MAX_NOTE_CHARS)
    # SLDC/ALDC intake: the per-DT import cap written into this plan, its instruction reference
    # and the intake's estimate of homes off if the cap is below the essential floor.
    dt_cap_kw: Optional[float] = Field(None, ge=0, le=2000)
    sldc_ref: Optional[str] = Field(None, max_length=80)
    sldc_homes_off_est: Optional[int] = Field(None, ge=0, le=10_000)


class OperatorNote(BaseModel):
    """Free-text note. The operator identity comes from the bearer token, not the body."""
    note: str = Field("", max_length=MAX_NOTE_CHARS)


_state_lock = threading.Lock()
_clock = {"dt_id": None, "date": None, "speed": 60.0, "start_time": "17:00", "set_at": time.time()}
_actions: dict[str, list] = {}


def _default_day(dt_id):
    days = _load(f"dt_{dt_id}", "days.json")
    return next((d["date"] for d in days if d.get("featured")), days[0]["date"])


def _replay_block(dt_id, at: Optional[str]):
    """Return (date, block index) for an explicit time or the running replay clock."""
    if at:
        try:
            iso = at[:-1] + "+00:00" if at.endswith("Z") else at
            ts = datetime.fromisoformat(iso)
            if ts.tzinfo is not None:
                ts = ts.astimezone(IST_TZ)
        except ValueError:
            raise HTTPException(422, "at must be ISO 8601, e.g. 2023-10-26T18:30")
        block = max(0, min(95, (ts.hour * 60 + ts.minute) // 15))
        return ts.date().isoformat(), block
    with _state_lock:
        clk_dt = _clock["dt_id"]
        clk_date = _clock["date"]
        start_time = _clock["start_time"]
        set_at = _clock["set_at"]
        speed = _clock["speed"]
    date = clk_date if clk_dt == dt_id and clk_date else _default_day(dt_id)
    h, m = map(int, start_time.split(":"))
    elapsed = max(0.0, (time.time() - set_at) / 60 * speed)
    minute = max(0, min(24 * 60 - 1, h * 60 + m + elapsed))
    return date, int(minute // 15)


def _iso(date, block):
    t = datetime.fromisoformat(date) + timedelta(minutes=15 * block)
    return t.strftime("%Y-%m-%dT%H:%M") + IST


@app.get("/api/meta")
def meta():
    return _load("meta.json")


@app.get("/api/dts", response_model=list[DT])
def list_dts():
    return _load("dts.json")


@app.get("/api/dts/{dt_id}", response_model=DT)
def get_dt(dt_id: str):
    if not dt_id or not _SAFE_SEGMENT_RE.match(dt_id):
        raise HTTPException(404, f"Unknown DT {dt_id}")
    for d in _load("dts.json"):
        if d["id"] == dt_id:
            return d
    raise HTTPException(404, f"Unknown DT {dt_id}")


@app.get("/api/fleet")
def fleet():
    return _load("fleet.json")


@app.get("/api/dts/{dt_id}/days")
def list_days(dt_id: str):
    get_dt(dt_id)
    return _load(f"dt_{dt_id}", "days.json")


@app.get("/api/dts/{dt_id}/band")
def band_schedule(dt_id: str):
    get_dt(dt_id)
    profiles = _load(f"dt_{dt_id}", "household_profiles.json")
    return {"dt_id": dt_id, "date": profiles.get("date"), "band_w_by_block": profiles.get("band_w_by_block", [])}


@app.get("/api/dts/{dt_id}/state", response_model=DTState)
def dt_state(dt_id: str, at: Optional[str] = Query(None, description="ISO time; default = replay clock")):
    get_dt(dt_id)
    date, block = _replay_block(dt_id, at)
    day = _load(f"dt_{dt_id}", f"day_{date}.json")
    b = day["blocks"][block]
    return DTState(
        dt_id=dt_id, at=_iso(date, block), block=block, loading_pct=b["loading_pct"], net_kw=b["net_kw"],
        phase_current_a=PhaseReading(r=b["phase_a"][0], y=b["phase_a"][1], b=b["phase_a"][2]),
        tail_voltage_v=b.get("tail_voltage_v"), battery_soc_pct=b.get("battery_soc_pct"),
        battery_kw=b["battery_kw"], homes_total=day["homes"], homes_on_band=b["homes_banded"],
        homes_shed=b["homes_shed"], active_event_id=b.get("event_id"),
        supply_limit_kw=b.get("allocation_kw"), data_age_min=3)


@app.get("/api/dts/{dt_id}/timeseries")
def timeseries(dt_id: str, date: Optional[str] = None,
               from_: Optional[int] = Query(None, alias="from", ge=0, le=95),
               to: Optional[int] = Query(None, ge=0, le=95)):
    """Per-block series for a replay day. ``from``/``to`` are block indices (0-95)."""
    get_dt(dt_id)
    if from_ is not None and to is not None and from_ > to:
        raise HTTPException(422, "'from' must be less than or equal to 'to'")
    day = _load(f"dt_{dt_id}", f"day_{date or _default_day(dt_id)}.json")
    blocks = day["blocks"][from_ or 0:(to + 1) if to is not None else None]
    return {"dt_id": dt_id, "date": day["date"], "day_type": day["day_type"], "label": day["label"], "blocks": blocks}


@app.get("/api/dts/{dt_id}/forecast")
def forecast(dt_id: str, date: Optional[str] = None):
    get_dt(dt_id)
    day = _load(f"dt_{dt_id}", f"day_{date or _default_day(dt_id)}.json")
    return {"dt_id": dt_id, "date": day["date"], **day["forecast"]}


@app.get("/api/events")
def list_events(dt_id: Optional[str] = None, date: Optional[str] = None,
                limit: int = Query(1000, ge=1, le=5000)):
    if dt_id:
        get_dt(dt_id)
        dts = [dt_id]
    else:
        dts = [d["id"] for d in _load("dts.json")]
    out = []
    for d in dts:
        for ev in _load(f"dt_{d}", "events.json"):
            if date and ev["date"] != date:
                continue
            # Same shape as the detail route and the static bundle: the console's Overview shows
            # the day's decision log from this list.
            out.append(_with_actions(ev))
    return out[:limit]



def _find_event(event_id):
    for d in _load("dts.json"):
        for ev in _load(f"dt_{d['id']}", "events.json"):
            if ev["id"] == event_id:
                return ev
    raise HTTPException(404, f"Unknown event {event_id}")


@app.get("/api/events/{event_id}")
def get_event(event_id: str):
    return _with_actions(_find_event(event_id))


def _with_actions(ev):
    """The event with operator actions applied: current status and the full decision log."""
    with _state_lock:
        acts = list(_actions.get(ev["id"], []))
    status = acts[-1]["status"] if acts else ev["status"]
    return ev | {"status": status, "decision_log": list(ev.get("decision_log", [])) + [a["log"] for a in acts]}


APPROVABLE = ("planned", "modified")


def _act(event_id, status, text, operator, allowed_from=None):
    ev = _find_event(event_id)
    entry = {"status": status, "log": {"time": datetime.now(IST_TZ).strftime("%H:%M") + " IST", "by": operator,
                                        "kind": "operator", "text": text}}
    with _state_lock:
        acts = _actions.get(event_id) or []
        cur = acts[-1]["status"] if acts else ev["status"]
        if cur == "cancelled":
            raise HTTPException(409, f"Event {event_id} is {cur}; it can no longer be changed.")
        if allowed_from is not None and cur not in allowed_from:
            if cur == status == "approved":
                by = acts[-1]["log"]["by"] if acts else "the plan"
                raise HTTPException(409, f"Event {event_id} is already approved by {by}.")
            raise HTTPException(409, f"Event {event_id} is {cur}; it must be "
                                     f"{' or '.join(allowed_from)} to be {status}.")
        _actions.setdefault(event_id, []).append(entry)
    return get_event(event_id)


@app.post("/api/events/{event_id}/approve")
def approve(event_id: str, body: OperatorNote = OperatorNote(),
            operator: str = Depends(require_operator)):
    return _act(event_id, "approved", f"Plan approved. {body.note}".strip(), operator,
                allowed_from=APPROVABLE)


@app.post("/api/events/{event_id}/modify")
def modify(event_id: str, body: EventModify, operator: str = Depends(require_operator)):
    parts = []
    if body.battery_reserve_kwh is not None:
        parts.append(f"battery reserve set to {body.battery_reserve_kwh:.0f} kWh")
    if body.band_floor_w is not None:
        parts.append(f"band floor set to {body.band_floor_w} W")
    if body.exclude_homes:
        parts.append(f"{len(body.exclude_homes)} homes excluded from banding")
    if body.dt_cap_kw is not None:
        parts.append(f"DT import capped at {body.dt_cap_kw:.1f} kW"
                     + (f" (SLDC/ALDC instruction {body.sldc_ref})" if body.sldc_ref else ""))
    if body.sldc_homes_off_est:
        parts.append(f"intake estimate: about {body.sldc_homes_off_est} homes off (projection not recalculated)")
    text = "Plan modified: " + (", ".join(parts) if parts else "no changes") + (f". {body.note}" if body.note else ".")
    # A modification is not an approval: the plan needs an explicit approve afterwards.
    return _act(event_id, "modified", text + " Awaiting approval.", operator)


class OperatorSyncItem(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    kind: Literal["enrol", "install", "call"]
    created: str = Field(..., max_length=40)
    payload: dict = Field(default_factory=dict)

    @field_validator("payload")
    @classmethod
    def _payload_size(cls, v: dict) -> dict:
        size = len(json.dumps(v, separators=(",", ":"), default=str).encode("utf-8"))
        if size > MAX_SYNC_PAYLOAD_BYTES:
            raise ValueError(f"payload is {size} bytes serialized (max {MAX_SYNC_PAYLOAD_BYTES})")
        return v


_operator_inbox: dict[str, dict] = {}


_operator_media: dict[str, dict] = {}


@app.post("/api/operator/media")
async def operator_media(request: Request, operator: str = Depends(require_operator)):
    """Upload one consent recording or photo as the raw request body.

    Returns a ``media_id`` (SHA-256 of the bytes) that a sync item references instead of
    carrying the file inline, so sync items stay under the per-item payload limit.
    Idempotent: the same bytes give the same id.
    """
    ctype = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if not ctype.startswith(MEDIA_TYPES):
        raise HTTPException(415, "Only audio/* or image/* uploads are accepted.")
    data = await request.body()
    if not data:
        raise HTTPException(400, "Empty upload.")
    if len(data) > MAX_MEDIA_BYTES:
        raise HTTPException(413, f"Media is {len(data)} bytes (max {MAX_MEDIA_BYTES}).")
    media_id = hashlib.sha256(data).hexdigest()
    with _state_lock:
        if media_id not in _operator_media:
            if len(_operator_media) >= MAX_MEDIA_ITEMS:
                raise HTTPException(507, "Media store is full; try again after the operator inbox is processed.")
            _operator_media[media_id] = {"type": ctype, "size": len(data), "received_by": operator, "data": data}
    return {"media_id": media_id, "type": ctype, "size": len(data)}


@app.post("/api/operator/sync")
def operator_sync(items: list[OperatorSyncItem], operator: str = Depends(require_operator)):
    """Receive the field operator app's offline queue. Idempotent on item id.

    At most 500 items per request (413) and 10 000 held in the inbox: a sync that would
    take it past that is refused whole with 507, nothing stored, so the app keeps the
    items queued and retries.
    """
    if len(items) > MAX_SYNC_ITEMS:
        raise HTTPException(413, f"Too many items in one sync (max {MAX_SYNC_ITEMS}).")
    accepted = []
    with _state_lock:
        new_ids = {it.id for it in items if it.id not in _operator_inbox}
        if len(_operator_inbox) + len(new_ids) > MAX_OPERATOR_INBOX:
            raise HTTPException(507, f"Operator inbox full ({MAX_OPERATOR_INBOX} items); "
                                     f"retry after it has been processed.")
        for it in items:
            if it.id not in _operator_inbox:
                _operator_inbox[it.id] = it.model_dump() | {"received_by": operator}
            accepted.append(it.id)
    return {"accepted": accepted, "count": len(accepted)}


@app.post("/api/events/{event_id}/cancel")
def cancel(event_id: str, body: OperatorNote = OperatorNote(),
           operator: str = Depends(require_operator)):
    return _act(event_id, "cancelled", f"Event cancelled. {body.note}".strip(), operator)


@app.get("/api/households")
def households(dt_id: str, segment: Optional[str] = None, q: Optional[str] = None):
    get_dt(dt_id)
    rows = _load(f"dt_{dt_id}", "households.json")
    if segment:
        rows = [r for r in rows if r["segment"] == segment]
    if q:
        rows = [r for r in rows if q.lower() in r["id"].lower()]
    return rows


@app.get("/api/households/{household_id}")
def household(household_id: str):
    m = _HH_ID_RE.match(household_id)
    if not m:
        raise HTTPException(404, f"Unknown household {household_id}")
    dt_id = f"DT-{m.group(1)}"
    get_dt(dt_id)
    for r in _load(f"dt_{dt_id}", "households.json"):
        if r["id"] == household_id:
            profiles = _load(f"dt_{dt_id}", "household_profiles.json")
            return r | {"profile": profiles["homes"].get(household_id), "profile_date": profiles["date"]}
    raise HTTPException(404, f"Unknown household {household_id}")


@app.get("/api/reports/monthly")
def monthly_report(dt_id: str):
    get_dt(dt_id)
    return _load(f"dt_{dt_id}", "reports.json")


@app.get("/api/protocol/samples")
def protocol_samples():
    return _load("protocol_samples.json")


@app.post("/api/sim/clock")
def set_clock(body: ClockSetting, operator: str = Depends(require_operator)):
    if body.dt_id is not None:
        get_dt(body.dt_id)
    data = body.model_dump()
    with _state_lock:
        for k in ("dt_id", "date", "speed", "start_time"):
            if k in body.model_fields_set or data[k] is not None:
                _clock[k] = data[k]
        _clock["set_at"] = time.time()
        return {k: v for k, v in _clock.items() if k != "set_at"}


@app.get("/api/sim/clock")
def get_clock():
    with _state_lock:
        return {k: v for k, v in _clock.items() if k != "set_at"}
