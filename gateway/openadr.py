"""OpenADR 2.0b XML adapter (VTN <-> SAANJH DT gateway VEN).

Produces and parses OpenADR 2.0b `oadrDistributeEvent`, `oadrCreatedEvent`, and
`oadrUpdateReport` payloads. XML is built with `xml.etree.ElementTree`; incoming XML is
parsed with `defusedxml` when it is installed (requirements.txt), which forbids DTDs,
entity expansion and external references. Without it, a stdlib fallback rejects any
DOCTYPE/ENTITY declaration before parsing.

Signatures: payloads are wrapped in `oadrSignedObject` as the schema requires, but
this module neither creates nor verifies XML signatures. Authenticity must come from
the transport (mTLS between VTN and VEN) until XML-DSig verification is added.

Scope note: this implements the OpenADR 2.0b message mapping used for DISCOM
interoperability testing; it is not OpenADR Alliance certified and requires mTLS
transport in production (see docs/POLICY_ALIGNMENT.md and docs/SECURITY.md).

    python -m gateway.openadr --sample
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
import re
import uuid
import xml.etree.ElementTree as ET

try:  # hardened parser when available
    from defusedxml import DefusedXmlException as _DefusedError
    from defusedxml.ElementTree import fromstring as _safe_fromstring
except ImportError:  # pragma: no cover - exercised only without defusedxml
    _DefusedError = None
    _safe_fromstring = None

NS = {
    "oadr": "http://openadr.org/oadr-2.0b/2012/07",
    "ei": "http://docs.oasis-open.org/ns/energyinterop/201110",
    "pyld": "http://docs.oasis-open.org/ns/energyinterop/201110/payloads",
    "xcal": "urn:ietf:params:xml:ns:icalendar-2.0",
    "emix": "http://docs.oasis-open.org/ns/emix/2011/06",
    "power": "http://docs.oasis-open.org/ns/emix/2011/06/power",
}

for _prefix, _uri in NS.items():
    ET.register_namespace(_prefix, _uri)

_DURATION_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")
_VALID_STATUSES = {"none", "far", "near", "active", "completed", "cancelled"}
_VALID_OPT = {"optIn", "optOut"}


def _q(prefix: str, tag: str) -> str:
    return f"{{{NS[prefix]}}}{tag}"


def _parse_iso(value: str, field: str) -> str:
    try:
        datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be valid ISO-8601 datetime, got {value!r}") from exc
    return value


def parse_iso_duration_minutes(duration: str) -> int:
    """Parse an ISO-8601 PT... duration string into integer minutes."""
    m = _DURATION_RE.match((duration or "").strip())
    if not m or not any(m.groups()):
        raise ValueError(f"invalid ISO-8601 duration: {duration!r}")
    hours = int(m.group(1) or 0)
    mins = int(m.group(2) or 0)
    secs = int(m.group(3) or 0)
    total_sec = hours * 3600 + mins * 60 + secs
    if total_sec <= 0:
        raise ValueError("duration must be positive")
    return max(1, round(total_sec / 60))


@dataclass
class DemandResponseEvent:
    event_id: str
    dt_id: str
    start_iso: str
    duration_min: int
    target_kw: float
    signal_name: str = "LOAD_DISPATCH"
    signal_type: str = "delta"
    signal_id: str = "SIG-1"
    modification_number: int = 0
    priority: int = 1
    status: str = "far"
    market_context: str = "http://demo-discom.example/dfpo"
    created_iso: str = "2023-04-04T12:00:00+05:30"

    def __post_init__(self) -> None:
        if not self.event_id or not self.event_id.strip():
            raise ValueError("event_id must not be empty")
        if not self.dt_id or not self.dt_id.strip():
            raise ValueError("dt_id must not be empty")
        _parse_iso(self.start_iso, "start_iso")
        _parse_iso(self.created_iso, "created_iso")
        if self.duration_min <= 0:
            raise ValueError(f"duration_min must be positive, got {self.duration_min}")
        if self.target_kw < 0:
            raise ValueError(f"target_kw must be non-negative, got {self.target_kw}")
        if self.modification_number < 0:
            raise ValueError("modification_number must be non-negative")
        if self.priority < 0:
            raise ValueError("priority must be non-negative")
        if self.status not in _VALID_STATUSES:
            raise ValueError(f"status must be one of {sorted(_VALID_STATUSES)}, got {self.status!r}")


def _payload_root(child_tag: str) -> tuple[ET.Element, ET.Element]:
    root = ET.Element(_q("oadr", "oadrPayload"))
    signed = ET.SubElement(root, _q("oadr", "oadrSignedObject"))
    body = ET.SubElement(signed, _q("oadr", child_tag))
    return root, body


def to_oadr_distribute_event(
    event: DemandResponseEvent,
    request_id: str | None = None,
    vtn_id: str = "DISCOM-VTN-DEMO",
) -> str:
    """Serialise a DemandResponseEvent into an OpenADR 2.0b oadrDistributeEvent XML."""
    root, dist = _payload_root("oadrDistributeEvent")
    ET.SubElement(dist, _q("ei", "eiResponse")).extend([
        _text_el("ei", "responseCode", "200"),
        _text_el("ei", "responseDescription", "OK"),
        _text_el("pyld", "requestID", request_id or f"REQ-{uuid.uuid4().hex[:8]}"),
    ])
    ET.SubElement(dist, _q("pyld", "requestID")).text = request_id or f"REQ-{uuid.uuid4().hex[:8]}"
    ET.SubElement(dist, _q("ei", "vtnID")).text = vtn_id

    oadr_ev = ET.SubElement(dist, _q("oadr", "oadrEvent"))
    ei_ev = ET.SubElement(oadr_ev, _q("ei", "eiEvent"))

    desc = ET.SubElement(ei_ev, _q("ei", "eventDescriptor"))
    ET.SubElement(desc, _q("ei", "eventID")).text = event.event_id
    ET.SubElement(desc, _q("ei", "modificationNumber")).text = str(event.modification_number)
    ET.SubElement(desc, _q("ei", "priority")).text = str(event.priority)
    ctx = ET.SubElement(desc, _q("ei", "eiMarketContext"))
    ET.SubElement(ctx, _q("emix", "marketContext")).text = event.market_context
    ET.SubElement(desc, _q("ei", "createdDateTime")).text = event.created_iso
    ET.SubElement(desc, _q("ei", "eventStatus")).text = event.status

    active = ET.SubElement(ei_ev, _q("ei", "eiActivePeriod"))
    props = ET.SubElement(active, _q("xcal", "properties"))
    dtstart = ET.SubElement(props, _q("xcal", "dtstart"))
    ET.SubElement(dtstart, _q("xcal", "date-time")).text = event.start_iso
    dur = ET.SubElement(props, _q("xcal", "duration"))
    ET.SubElement(dur, _q("xcal", "duration")).text = f"PT{event.duration_min}M"

    signals = ET.SubElement(ei_ev, _q("ei", "eiEventSignals"))
    sig = ET.SubElement(signals, _q("ei", "eiEventSignal"))
    ET.SubElement(sig, _q("ei", "intervals"))
    ET.SubElement(sig, _q("ei", "signalName")).text = event.signal_name
    ET.SubElement(sig, _q("ei", "signalType")).text = event.signal_type
    ET.SubElement(sig, _q("ei", "signalID")).text = event.signal_id
    cur_val = ET.SubElement(sig, _q("ei", "currentValue"))
    pf = ET.SubElement(cur_val, _q("ei", "payloadFloat"))
    ET.SubElement(pf, _q("ei", "value")).text = f"{event.target_kw:.3f}"
    power_real = ET.SubElement(sig, _q("power", "powerReal"))
    ET.SubElement(power_real, _q("power", "itemDescription")).text = "RealPower"
    ET.SubElement(power_real, _q("power", "itemUnits")).text = "W"
    ET.SubElement(power_real, _q("emix", "siScaleCode")).text = "k"

    target = ET.SubElement(ei_ev, _q("ei", "eiTarget"))
    ET.SubElement(target, _q("ei", "resourceID")).text = event.dt_id

    ET.SubElement(oadr_ev, _q("oadr", "oadrResponseRequired")).text = "always"
    return ET.tostring(root, encoding="unicode")


def to_oadr_created_event(
    event_id: str,
    ven_id: str,
    opt_type: str = "optIn",
    modification_number: int = 0,
    request_id: str | None = None,
) -> str:
    """Serialise an oadrCreatedEvent response from the SAANJH VEN to the DISCOM VTN."""
    if not event_id or not ven_id:
        raise ValueError("event_id and ven_id must not be empty")
    if opt_type not in _VALID_OPT:
        raise ValueError(f"opt_type must be one of {sorted(_VALID_OPT)}, got {opt_type!r}")
    root, created = _payload_root("oadrCreatedEvent")
    ei_created = ET.SubElement(created, _q("ei", "eiCreatedEvent"))
    ET.SubElement(ei_created, _q("ei", "eiResponse")).extend([
        _text_el("ei", "responseCode", "200"),
        _text_el("ei", "responseDescription", "OK"),
        _text_el("pyld", "requestID", request_id or f"REQ-{uuid.uuid4().hex[:8]}"),
    ])
    resps = ET.SubElement(ei_created, _q("ei", "eventResponses"))
    resp = ET.SubElement(resps, _q("ei", "eventResponse"))
    ET.SubElement(resp, _q("ei", "responseCode")).text = "200"
    ET.SubElement(resp, _q("ei", "responseDescription")).text = "OK"
    ET.SubElement(resp, _q("pyld", "requestID")).text = request_id or f"REQ-{uuid.uuid4().hex[:8]}"
    q_ev = ET.SubElement(resp, _q("ei", "qualifiedEventID"))
    ET.SubElement(q_ev, _q("ei", "eventID")).text = event_id
    ET.SubElement(q_ev, _q("ei", "modificationNumber")).text = str(modification_number)
    ET.SubElement(resp, _q("ei", "optType")).text = opt_type
    ET.SubElement(ei_created, _q("ei", "venID")).text = ven_id
    return ET.tostring(root, encoding="unicode")


def to_oadr_report(
    dt_id: str,
    event_id: str,
    delivered_kwh: float,
    battery_kwh: float,
    avg_relief_kw: float,
    timestamp_iso: str,
    ven_id: str | None = None,
    report_request_id: str = "REP-REQ-1",
) -> str:
    """Serialise delivered DT flexibility telemetry into an OpenADR 2.0b oadrUpdateReport."""
    if not dt_id or not event_id:
        raise ValueError("dt_id and event_id must not be empty")
    if delivered_kwh < 0 or battery_kwh < 0 or avg_relief_kw < 0:
        raise ValueError("report energy and power figures must be non-negative")
    _parse_iso(timestamp_iso, "timestamp_iso")

    root, update = _payload_root("oadrUpdateReport")
    ET.SubElement(update, _q("pyld", "requestID")).text = f"REQ-{uuid.uuid4().hex[:8]}"
    ET.SubElement(update, _q("ei", "venID")).text = ven_id or f"VEN-{dt_id}"

    rep = ET.SubElement(update, _q("oadr", "oadrReport"))
    ET.SubElement(rep, _q("xcal", "dtstart")).append(_text_el("xcal", "date-time", timestamp_iso))
    ET.SubElement(rep, _q("ei", "eiReportID")).text = f"RPT-{dt_id}-{event_id}"
    ET.SubElement(rep, _q("ei", "reportRequestID")).text = report_request_id
    ET.SubElement(rep, _q("ei", "reportSpecifierID")).text = "SAANJH-FLEX-MV"
    ET.SubElement(rep, _q("ei", "reportName")).text = "TELEMETRY_USAGE"
    ET.SubElement(rep, _q("ei", "createdDateTime")).text = timestamp_iso

    intervals = ET.SubElement(rep, _q("ei", "intervals"))
    for rid, val in (
        (f"{dt_id}:avg_relief_kw", avg_relief_kw),
        (f"{dt_id}:delivered_kwh", delivered_kwh),
        (f"{dt_id}:battery_kwh", battery_kwh),
    ):
        iv = ET.SubElement(intervals, _q("ei", "interval"))
        ET.SubElement(iv, _q("xcal", "dtstart")).append(_text_el("xcal", "date-time", timestamp_iso))
        pl = ET.SubElement(iv, _q("oadr", "oadrReportPayload"))
        ET.SubElement(pl, _q("ei", "rID")).text = rid
        pf = ET.SubElement(pl, _q("ei", "payloadFloat"))
        ET.SubElement(pf, _q("ei", "value")).text = f"{val:.3f}"
    return ET.tostring(root, encoding="unicode")


def from_oadr_event(xml_text: str) -> DemandResponseEvent:
    """Parse and validate an OpenADR 2.0b oadrDistributeEvent XML string."""
    if not xml_text or "<!DOCTYPE" in xml_text.upper() or "<!ENTITY" in xml_text.upper():
        raise ValueError("invalid or unsafe XML input")
    try:
        root = _safe_fromstring(xml_text) if _safe_fromstring else ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError(f"malformed XML: {exc}") from exc
    except Exception as exc:  # defusedxml raises its own exception types
        if _DefusedError is not None and isinstance(exc, _DefusedError):
            raise ValueError(f"invalid or unsafe XML input: {exc}") from exc
        raise

    ei_ev = root.find(".//ei:eiEvent", NS)
    if ei_ev is None:
        raise ValueError("missing ei:eiEvent element")

    def req(parent: ET.Element, xpath: str, label: str) -> str:
        el = parent.find(xpath, NS)
        if el is None or not (el.text or "").strip():
            raise ValueError(f"missing required OpenADR field: {label}")
        return el.text.strip()

    event_id = req(ei_ev, "./ei:eventDescriptor/ei:eventID", "eventID")
    mod_str = req(ei_ev, "./ei:eventDescriptor/ei:modificationNumber", "modificationNumber")
    prio_el = ei_ev.find("./ei:eventDescriptor/ei:priority", NS)
    priority = int(prio_el.text.strip()) if prio_el is not None and prio_el.text else 1
    status = req(ei_ev, "./ei:eventDescriptor/ei:eventStatus", "eventStatus")
    created_el = ei_ev.find("./ei:eventDescriptor/ei:createdDateTime", NS)
    created_iso = created_el.text.strip() if created_el is not None and created_el.text else "2023-04-04T12:00:00+05:30"
    ctx_el = ei_ev.find(".//emix:marketContext", NS)
    market_context = ctx_el.text.strip() if ctx_el is not None and ctx_el.text else "http://demo-discom.example/dfpo"

    start_iso = req(ei_ev, "./ei:eiActivePeriod/xcal:properties/xcal:dtstart/xcal:date-time", "dtstart")
    duration_str = req(ei_ev, "./ei:eiActivePeriod/xcal:properties/xcal:duration/xcal:duration", "duration")
    duration_min = parse_iso_duration_minutes(duration_str)

    sig = ei_ev.find("./ei:eiEventSignals/ei:eiEventSignal", NS)
    if sig is None:
        raise ValueError("missing required OpenADR field: eiEventSignal")
    signal_name = req(sig, "./ei:signalName", "signalName")
    signal_type = req(sig, "./ei:signalType", "signalType")
    sig_id_el = sig.find("./ei:signalID", NS)
    signal_id = sig_id_el.text.strip() if sig_id_el is not None and sig_id_el.text else "SIG-1"
    val_str = req(sig, "./ei:currentValue/ei:payloadFloat/ei:value", "payloadFloat/value")

    dt_id = req(ei_ev, "./ei:eiTarget/ei:resourceID", "resourceID")

    return DemandResponseEvent(
        event_id=event_id,
        dt_id=dt_id,
        start_iso=start_iso,
        duration_min=duration_min,
        target_kw=float(val_str),
        signal_name=signal_name,
        signal_type=signal_type,
        signal_id=signal_id,
        modification_number=int(mod_str),
        priority=priority,
        status=status,
        market_context=market_context,
        created_iso=created_iso,
    )


def _text_el(prefix: str, tag: str, text: str) -> ET.Element:
    el = ET.Element(_q(prefix, tag))
    el.text = text
    return el


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true", help="print sample OpenADR 2.0b payloads")
    parser.add_argument("--event-id", default="EV-0423-0404-1900")
    parser.add_argument("--dt-id", default="DT-0423")
    parser.add_argument("--start", default="2023-04-04T19:00:00+05:30")
    parser.add_argument("--duration-min", type=int, default=180)
    parser.add_argument("--target-kw", type=float, default=34.7)
    args = parser.parse_args(argv)

    ev = DemandResponseEvent(
        event_id=args.event_id,
        dt_id=args.dt_id,
        start_iso=args.start,
        duration_min=args.duration_min,
        target_kw=args.target_kw,
    )
    xml_out = to_oadr_distribute_event(ev)
    parsed = from_oadr_event(xml_out)
    assert parsed.event_id == ev.event_id and parsed.dt_id == ev.dt_id
    print(xml_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
