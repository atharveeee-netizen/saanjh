import { expect, test } from "@playwright/test";
import { allocateCut, SldcDt, windowSpan } from "../src/console/sldc";
import { dtFromEventId, homeKey, sameHome, toEventHomeId, toHouseholdId } from "../src/data/ids";
import { csvCell } from "../src/design/csv";
import { APPLIANCES, switchOffPlan } from "../src/household/appliances";
import { messages, smsInfo } from "../src/household/smsCopy";
import { allScreens, USSD_SCREEN_MAX, UssdState } from "../src/household/ussdCopy";
import { clock12, Lang } from "../src/i18n";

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
