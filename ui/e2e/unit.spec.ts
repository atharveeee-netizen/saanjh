import { expect, test } from "@playwright/test";
import { allocateCut, SldcDt, windowSpan } from "../src/console/sldc";
import { dtFromEventId, homeKey, sameHome, toEventHomeId, toHouseholdId } from "../src/data/ids";
import { householdsSummary } from "../src/console/householdsSummary";
import { csvCell } from "../src/design/csv";
import fs from "node:fs";
import path from "node:path";
import { APPLIANCES, bandListText, switchOffPlan } from "../src/household/appliances";
import { messages, smsInfo } from "../src/household/smsCopy";
import { allScreens, USSD_SCREEN_MAX, UssdState } from "../src/household/ussdCopy";
import { clock12, clockRange, clockUntil, consentScript, Lang, t } from "../src/i18n";
import { CITY_DTS, DispatchMode, SCENARIOS, ScenarioKey, simulateDt } from "../src/console/citySim";

// Pure helpers, run in Node by Playwright (no browser, no server).

test.describe("home ID mapping (F4)", () => {
  test("event_households and households.json IDs name the same home", () => {
    expect(toHouseholdId("H-0423-0001")).toBe("HH-0423-001");
    expect(toHouseholdId("H-0187-0200")).toBe("HH-0187-200");
    expect(toEventHomeId("HH-0423-001")).toBe("H-0423-0001");
    expect(toHouseholdId("HH-0423-017")).toBe("HH-0423-017");
    expect(sameHome("H-0423-0017", "HH-0423-017")).toBe(true);
    expect(sameHome("H-0423-0017", "HH-0187-017")).toBe(false);
    expect(homeKey("H-0423-0250")).toBe("0423/250");
    expect(homeKey("SIM-0423-0001")).toBeNull();
    expect(toHouseholdId("not-a-home")).toBe("not-a-home");
  });
  test("event IDs carry their transformer", () => {
    expect(dtFromEventId("EV-0187-0706-1915")).toBe("DT-0187");
    expect(dtFromEventId("EV-0423-0629-2230")).toBe("DT-0423");
    expect(dtFromEventId("whatever")).toBeNull();
  });
});

test("X2: household summary counts against the transformer's homes, never '0 of 0'", () => {
  expect(householdsSummary(101, 101, 250)).toBe("101 of 250 homes on this transformer were banded, disconnected or tripped; the other 149 kept full supply.");
  expect(householdsSummary(0, 0, 250)).toBe("No home on this transformer was banded, disconnected or tripped; all 250 kept full supply.");
  expect(householdsSummary(0, 0, undefined)).not.toContain("0 of 0");
});

test("csvCell keeps negative numbers numeric and still guards formulas (F6)", () => {
  expect(csvCell(-12.5)).toBe("-12.5");
  expect(csvCell("-3")).toBe("-3");
  expect(csvCell("=1+1")).toBe("'=1+1");
  expect(csvCell("-1+2")).toBe("'-1+2");
  expect(csvCell("@SUM(A1)")).toBe("'@SUM(A1)");
  expect(csvCell("a,b")).toBe('"a,b"');
});

test.describe("SLDC allocation (D1/J7)", () => {
  const flat = (kw: number) => Array.from({ length: 24 }, () => kw);
  const dts: SldcDt[] = [
    { dt_id: "A", rating_kva: 100, homes: 250, feeder: "F1", gateway: true, forecast_p50: flat(60), battery_usable_kwh: 80, battery_power_kw: 40 },
    { dt_id: "B", rating_kva: 100, homes: 200, feeder: "F1", gateway: true, forecast_p50: flat(40), battery_usable_kwh: 0, battery_power_kw: 0 },
    { dt_id: "C", rating_kva: 100, homes: 200, feeder: "F1", gateway: false, forecast_p50: flat(50) },
    { dt_id: "D", rating_kva: 100, homes: 200, feeder: "F2", gateway: true, forecast_p50: flat(50), battery_usable_kwh: 80, battery_power_kw: 40 },
    { dt_id: "E", rating_kva: 100, homes: 200, feeder: null, gateway: false, forecast_p50: flat(50) },
  ];
  const ins = { ref: "X", received: "18:00", feeder: "F1", from: "19:00", to: "22:00", feederOpen: false, pf: 0.95 };

  test("only gateway DTs on the feeder get caps; cuts add up; others are listed", () => {
    const r = allocateCut(dts, { ...ins, mw: 0.03 });
    if (!r.ok) throw new Error(r.error);
    expect(r.rows.map((x) => x.dt_id)).toEqual(["A", "B"]);
    expect(r.noGateway.map((x) => x.dt_id)).toEqual(["C"]);
    expect(r.unmapped).toEqual(["E"]);
    expect(r.total_cut_kw).toBeCloseTo(30, 6);
    expect(r.homes_off).toBe(0);
    // kVA on the stated pf.
    expect(r.rows[0].cap_kva).toBeCloseTo(r.rows[0].cap_kw / 0.95, 6);
  });

  test("a cap below the essential floor warns with an estimated homes-off count", () => {
    // A: floor min(60, 250*0.5*0.4=50) = 50, battery min(40, 80/3) = 26.7 → can hold 23.3 kW; B: floor 40 (load), no battery → 40.
    const r = allocateCut(dts, { ...ins, mw: 0.07 });
    if (!r.ok) throw new Error(r.error);
    expect(r.feasible).toBe(true);
    expect(r.headroom_kw).toBeCloseTo(60 - (50 - 80 / 3), 3);
    expect(r.homes_off).toBeGreaterThan(0);
    expect(r.rows.some((x) => !x.holds)).toBe(true);
  });

  test("minutes are honoured, from = to is refused, and the combined peak decides feasibility", () => {
    expect(windowSpan("19:30", "21:15")).toEqual({ hours: [19, 20, 21], window_h: 1.75 });
    expect(windowSpan("23:30", "00:30")).toEqual({ hours: [23, 0], window_h: 1 });
    expect(windowSpan("19:00", "19:00")).toBeNull();
    expect(allocateCut(dts, { ...ins, mw: 0.01, to: "19:00" }).ok).toBe(false);
    const peaky: SldcDt[] = [
      { ...dts[0], forecast_p50: flat(10).map((v, h) => (h === 19 ? 60 : v)) },
      { ...dts[1], forecast_p50: flat(10).map((v, h) => (h === 20 ? 60 : v)) },
    ];
    // Sum of own peaks = 120 kW, but the combined peak is 70 kW: 100 kW is not feasible.
    const r = allocateCut(peaky, { ...ins, mw: 0.1 });
    if (!r.ok) throw new Error(r.error);
    expect(r.combined_peak_kw).toBeCloseTo(70, 6);
    expect(r.feasible).toBe(false);
  });

  test("a cut beyond the gateway DTs is reported as unmet, not shed by the feeder (Y1)", () => {
    // A + B forecast 100 kW; C (no gateway) is not capped. 0.13 MW leaves 30 kW unmet.
    const r = allocateCut(dts, { ...ins, mw: 0.13 });
    if (!r.ok) throw new Error(r.error);
    expect(r.feasible).toBe(false);
    expect(r.total_cut_kw).toBeCloseTo(100, 6);
    expect(r.unmet_kw).toBeCloseTo(30, 6);
    expect(r.rows.every((x) => x.cap_kw === 0)).toBe(true);
    const ok = allocateCut(dts, { ...ins, mw: 0.03 });
    if (!ok.ok) throw new Error(ok.error);
    expect(ok.unmet_kw).toBe(0);
  });

  test("feeder open: every DT on the feeder to 0 kW", () => {
    const r = allocateCut(dts, { ...ins, mw: 0.08, feederOpen: true });
    if (!r.ok) throw new Error(r.error);
    expect(r.rows.every((x) => x.cap_kw === 0)).toBe(true);
    expect(r.open_kw).toBeCloseTo(150, 6);
    expect(r.homes_off).toBe(650);
  });
});

test.describe("household copy (H1–H4, H6)", () => {
  const states: UssdState[] = [];
  for (const home of ["inv", "noinv"] as const)
    for (const invOptedOut of [false, true])
      for (const noinvBand of [500, 750, "out"] as const)
        for (const hasEvent of [true, false])
          states.push({ home, invOptedOut, noinvBand, start: "19:45", end: "24:00", dateLabel: "x", hasEvent, bandW: 500 });

  test(`every Hindi and Marathi USSD screen fits in ${USSD_SCREEN_MAX} characters`, () => {
    const long: string[] = [];
    for (const lang of ["hi", "mr"] as Lang[])
      for (const st of states)
        for (const s of allScreens(lang, st)) {
          const n = [...s.text].length;
          if (n > USSD_SCREEN_MAX && !long.includes(`${lang} ${s.id}: ${n} "${s.text}"`)) long.push(`${lang} ${s.id}: ${n} "${s.text}"`);
        }
    expect(long).toEqual([]);
  });

  test("opted-out homes never see the band promise; START is offered", () => {
    for (const lang of ["hi", "mr", "en"] as Lang[]) {
      const st: UssdState = { home: "noinv", invOptedOut: false, noinvBand: "out", start: "19:00", end: "22:00", dateLabel: "x", hasEvent: true, bandW: 500 };
      const screens = allScreens(lang, st);
      const short = screens.filter((s) => /^(shortfall|band|supply)#/.test(s.id)).map((s) => s.text).join(" ");
      expect(short).not.toMatch(/500W तक बिजली रहेगी|up to 500 W stays|500W पर्यंत वीज राहील/);
      expect(screens.find((s) => s.id === "home")!.text).toMatch(/START/);
    }
  });

  test("SMS fit one part, except the no-inverter day-ahead notice (≤ 2 parts); Hindi/Marathi start with सांझ:", () => {
    for (const lang of ["hi", "mr", "en"] as Lang[])
      for (const inverter of [true, false])
        for (const money of ["₹64", null]) {
          const m = messages(lang, { s: "19:45", e: "24:00", d: "x", mins: 185, money, inverter, bandW: 500 });
          for (const [k, v] of Object.entries(m)) {
            const info = smsInfo(v.sms);
            if (k === "dayahead" && !inverter) expect(info.parts, `${lang} ${k}`).toBeLessThanOrEqual(2);
            else expect(info.parts, `${lang} ${k} ${inverter} (${info.len}): ${v.sms}`).toBe(1);
            expect(v.sms).not.toContain("₹—");
            if (lang !== "en") expect(v.sms.startsWith("सांझ"), v.sms).toBe(true);
          }
          expect(m.dayahead.sms).toContain("STOP");
          if (!inverter) expect(m.dayahead.sms).toMatch(/पूरी कट|पूर्ण बंद|full cuts/);
        }
  });

  // Every 15-minute window up to 6 h long, plus every event window in the bundle (Z1/Z3): the 12-hour
  // ranges are longest for windows like "सकाळी 10:15–दुपारी 12:15".
  const hhmm = (x: number) => (x === 96 ? "24:00" : `${String(Math.floor(x / 4)).padStart(2, "0")}:${String((x % 4) * 15).padStart(2, "0")}`);
  const windows = new Set<string>();
  for (let a = 0; a < 96; a++) for (let d = 1; d <= 24; d++) windows.add(`${hhmm(a)}|${hhmm(Math.min(96, a + d))}`);
  for (const dt of ["DT-0423", "DT-0187"]) {
    const f = path.resolve(process.cwd(), `public/data/dt_${dt}/events.json`);
    if (fs.existsSync(f)) for (const e of JSON.parse(fs.readFileSync(f, "utf8")) as { start: string; end: string }[]) windows.add(`${e.start}|${e.end}`);
  }

  test("every Hindi/Marathi SMS fits one UCS-2 part (70) for any window; only the no-inverter day-ahead may take 2 (67 each)", () => {
    const over: string[] = [];
    windows.forEach((w) => {
      const [s, e] = w.split("|");
      for (const lang of ["hi", "mr", "en"] as Lang[])
        for (const inverter of [true, false])
          for (const bandW of [500, 750]) {
            const m = messages(lang, { s, e, d: "x", mins: 185, money: "₹1,264", inverter, bandW });
            for (const [k, v] of Object.entries(m)) {
              const info = smsInfo(v.sms);
              const limit = k === "dayahead" && !inverter ? 2 : 1;
              if (info.parts > limit) over.push(`${lang} ${k} inv=${inverter} ${w} (${info.len}): ${v.sms}`);
              if (lang !== "en" && limit === 1 && info.len > 70) over.push(`${lang} ${k} ${w} ${info.len} > 70`);
            }
          }
    });
    expect(over.slice(0, 5)).toEqual([]);
  });

  test("12-hour ranges say the period once (Z1)", () => {
    expect(clockRange("19:30", "19:45", "hi", true)).toBe("शाम 7:30–7:45");
    expect(clockRange("19:30", "19:45", "mr", true)).toBe("सायं. 7:30–7:45");
    expect(clockRange("19:30", "19:45", "en")).toBe("7:30–7:45 pm");
    expect(clockRange("19:30", "19:45", "en", true)).toBe("7:30-7:45 pm"); // GSM-7: no en dash in English SMS
    expect(clockRange("19:15", "24:00", "hi", true)).toBe("शाम 7:15–रात 12");
    expect(clockRange("19:15", "24:00", "hi")).toBe("शाम 7:15 से रात 12 बजे तक");
    expect(clockRange("19:30", "19:45", "hi")).toBe("शाम 7:30 से 7:45 बजे तक");
    expect(clockRange("19:15", "24:00", "mr")).toBe("संध्याकाळी 7:15 ते रात्री 12");
    expect(clockUntil("19:45", "hi")).toBe("शाम 7:45 बजे तक");
    expect(clockUntil("24:00", "en")).toBe("until 12 am");
  });

  test("Hindi/Marathi copy avoids the remaining jargon (Z2)", () => {
    for (const lang of ["hi", "mr"] as Lang[]) {
      const dict = ["tariff_hint", "tariff_pending", "no_inverter_note", "ussd_menu", "stop_title", "meter_hint"].map((k) => t(lang, k)).join(" ");
      const all = `${dict} ${consentScript(lang).join(" ")}`;
      expect(all).not.toMatch(/सिंक|USSD|SAANJH|digits|देना बंद|देणे थांबवा/);
      expect(all).toContain("*XXX#");
    }
    expect(t("hi", "meter_hint")).toBe("8 से 12 अंक");
    expect(t("hi", "stop_title")).toBe("इन्वर्टर से बिजली लेना बंद करें");
    expect(t("hi", "tariff_pending")).toContain("भेजने के बाद");
    expect(t("mr", "tariff_pending")).toContain("पाठवल्यानंतर");
    expect(consentScript("hi")[0].startsWith("सांझ")).toBe(true);
    // Devanagari keyword aliases are offered next to the Latin keywords.
    const hi = messages("hi", { s: "19:45", e: "24:00", d: "x", mins: 185, money: null, inverter: true, bandW: 500 });
    expect(hi.help.sms).toContain("शिकायत");
    expect(hi.help.chat).toMatch(/रोकें.*शुरू.*शिकायत/);
    expect(hi.stop.sms).toContain("START/शुरू");
    const mr = messages("mr", { s: "19:45", e: "24:00", d: "x", mins: 185, money: null, inverter: true, bandW: 500 });
    expect(mr.help.chat).toMatch(/थांबवा.*सुरू.*तक्रार/);
    expect(mr.stop.sms).toContain("START/सुरू");
  });

  test("the 750 W band lists the cooler and does not warn that it trips (Z4)", () => {
    for (const lang of ["hi", "mr", "en"] as Lang[]) {
      const txt = bandListText(lang, 750);
      expect(txt).toMatch(/कूलर|cooler/);
      expect(txt).not.toMatch(/कूलर (या|किंवा)|cooler or|cooler, iron/i);
      const scr = allScreens(lang, { home: "noinv", invOptedOut: false, noinvBand: 750, start: "19:45", end: "24:00", dateLabel: "x", hasEvent: true, bandW: 500 })
        .filter((x) => x.id.startsWith("band#")).map((x) => x.text).join(" ");
      expect(scr).toMatch(/750 ?W/);
      expect(scr).toMatch(/कूलर|cooler/);
      expect(scr).not.toMatch(/कूलर, (प्रेस|इस्त्री)|cooler, iron/i);
    }
    expect(bandListText("hi", 500)).toMatch(/कूलर या मिक्सी चलाने से मीटर बंद/);
  });

  test("12-hour local times", () => {
    expect(clock12("19:45", "hi")).toBe("शाम 7:45");
    expect(clock12("22:00", "hi")).toBe("रात 10");
    expect(clock12("24:00", "hi")).toBe("रात 12");
    expect(clock12("19:00", "mr")).toBe("संध्याकाळी 7");
    expect(clock12("06:15", "en")).toBe("6:15 am");
  });

  test("switch-off advice gets under the band", () => {
    const on = { fan: true, light: true, fridge: true, phone: true, tv: true, cooler: true, mixer: true };
    const off = switchOffPlan(on, 500);
    const left = APPLIANCES.filter((a) => on[a.key as keyof typeof on] && !off.includes(a)).reduce((s, a) => s + a.w, 0);
    expect(left).toBeLessThanOrEqual(500);
    // Over by 110 W: the smallest single optional appliance that is enough (the cooler), not everything.
    expect(switchOffPlan({ fan: true, light: true, fridge: true, phone: true, tv: true, cooler: true }, 500).map((a) => a.key)).toEqual(["cooler"]);
    expect(switchOffPlan({ fan: true, light: true }, 500)).toEqual([]);
  });
});

test("City Grid: the TypeScript model matches the Python golden file (one model, two copies)", () => {
  const g = JSON.parse(fs.readFileSync(path.resolve(process.cwd(), "e2e/fixtures/city_sim_golden.json"), "utf8")) as
    { step: number; fields: string[]; runs: Record<string, Record<string, (number | string)[]>> };
  const key: Record<string, keyof ReturnType<typeof simulateDt>[number]> = {
    net_kw: "netKw", bess_soc_pct: "bessSocPct", homes_ok: "homesOk", homes_banded: "homesBanded", homes_shed: "homesShed", status: "status",
  };
  let compared = 0;
  for (const [run, want] of Object.entries(g.runs)) {
    const [sc, mode, id] = run.split("/");
    const spec = CITY_DTS.find((d) => d.id === id)!;
    const rows = simulateDt(spec, SCENARIOS[sc as ScenarioKey], mode as DispatchMode).filter((_, i) => i % g.step === 0);
    for (const f of g.fields) {
      const got = rows.map((r) => r[key[f]]);
      want[f].forEach((w, i) => {
        if (typeof w === "number") expect(got[i] as number, `${run} ${f} #${i}`).toBeCloseTo(w, 2);
        else expect(got[i], `${run} ${f} #${i}`).toBe(w);
        compared++;
      });
    }
  }
  expect(Object.keys(g.runs)).toHaveLength(Object.keys(SCENARIOS).length * 2 * CITY_DTS.length);
  expect(compared).toBeGreaterThan(5000);
});
