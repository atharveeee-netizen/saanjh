"""Tests for the OpenADR 2.0b XML adapter (gateway/openadr.py)."""
from __future__ import annotations

import xml.etree.ElementTree as ET
import pytest

from gateway.openadr import (
    NS,
    DemandResponseEvent,
    from_oadr_event,
    main as openadr_main,
    to_oadr_created_event,
    to_oadr_distribute_event,
    to_oadr_report,
)


def test_distribute_event_roundtrip_and_namespaces():
    ev = DemandResponseEvent(
        event_id="EV-0423-0404-1900",
        dt_id="DT-0423",
        start_iso="2023-04-04T19:00:00+05:30",
        duration_min=180,
        target_kw=34.7,
        status="active",
        priority=2,
    )
    xml_text = to_oadr_distribute_event(ev, request_id="REQ-TEST-1", vtn_id="UPPCL-VTN")
    assert "http://openadr.org/oadr-2.0b/2012/07" in xml_text
    assert "http://docs.oasis-open.org/ns/energyinterop/201110" in xml_text

    root = ET.fromstring(xml_text)
    assert root.find(".//ei:vtnID", NS).text == "UPPCL-VTN"
    assert root.find(".//xcal:duration/xcal:duration", NS).text == "PT180M"

    parsed = from_oadr_event(xml_text)
    assert parsed.event_id == ev.event_id
    assert parsed.dt_id == ev.dt_id
    assert parsed.start_iso == ev.start_iso
    assert parsed.duration_min == 180
    assert parsed.target_kw == pytest.approx(34.7)
    assert parsed.status == "active"
    assert parsed.priority == 2


def test_created_event_and_update_report():
    created_xml = to_oadr_created_event(
        event_id="EV-0423-0404-1900",
        ven_id="VEN-DT-0423",
        opt_type="optIn",
        request_id="REQ-ACK-1",
    )
    root = ET.fromstring(created_xml)
    assert root.find(".//ei:optType", NS).text == "optIn"
    assert root.find(".//ei:venID", NS).text == "VEN-DT-0423"

    report_xml = to_oadr_report(
        dt_id="DT-0423",
        event_id="EV-0423-0404-1900",
        delivered_kwh=9.4,
        battery_kwh=73.6,
        avg_relief_kw=24.5,
        timestamp_iso="2023-04-04T20:00:00+05:30",
    )
    rep_root = ET.fromstring(report_xml)
    rids = [el.text for el in rep_root.findall(".//ei:rID", NS)]
    assert "DT-0423:delivered_kwh" in rids
    assert "DT-0423:battery_kwh" in rids
    assert "DT-0423:avg_relief_kw" in rids


def test_invalid_inputs_rejected():
    with pytest.raises(ValueError, match="duration_min"):
        DemandResponseEvent("EV-1", "DT-1", "2023-04-04T19:00:00+05:30", 0, 10.0)

    with pytest.raises(ValueError, match="target_kw"):
        DemandResponseEvent("EV-1", "DT-1", "2023-04-04T19:00:00+05:30", 60, -5.0)

    with pytest.raises(ValueError, match="opt_type"):
        to_oadr_created_event("EV-1", "VEN-1", opt_type="optMaybe")

    with pytest.raises(ValueError, match="malformed XML"):
        from_oadr_event("<oadrPayload>")

    with pytest.raises(ValueError, match="unsafe XML"):
        from_oadr_event("<!DOCTYPE foo><oadrPayload/>")

    with pytest.raises(ValueError, match="missing ei:eiEvent"):
        from_oadr_event(f'<oadr:oadrPayload xmlns:oadr="{NS["oadr"]}"/>')


def test_cli_sample_smoke(capsys):
    assert openadr_main(["--sample"]) == 0
    captured = capsys.readouterr()
    assert "EV-0423-0404-1900" in captured.out
    assert from_oadr_event(captured.out).dt_id == "DT-0423"


def test_hardened_parser_used_when_available():
    import gateway.openadr as oadr
    pytest.importorskip("defusedxml")
    assert oadr._safe_fromstring is not None
    # The parser itself refuses DTDs/entities, independent of the string pre-check.
    with pytest.raises(oadr._DefusedError):
        oadr._safe_fromstring('<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>')


def test_signature_limitation_is_documented():
    import gateway.openadr as oadr
    assert "neither creates nor verifies XML signatures" in oadr.__doc__
