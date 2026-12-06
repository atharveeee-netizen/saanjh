import { useState } from "react";
import { Link } from "react-router-dom";
import { pickEvent } from "../data/api";
import { useEvents, useMeta } from "../data/hooks";
import { eventEndLabel } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { Panel, StatusBadge } from "../design/data";
import { cx, SegmentedControl } from "../design/primitives";
import { clock12, clockRange, fmtDateLang, Lang, LANGS, REVIEW_NOTE, rupees } from "../i18n";
import { LangSwitch, PhoneFrame } from "../pages/PhoneFrame";
import { BAND_W } from "./appliances";
import { household, optedOut, useHousehold } from "./householdState";
import { messages, MsgKey, smsInfo } from "./smsCopy";
import { USSD_CODE, USSD_CODE_NOTE } from "./ussdCode";

export { smsInfo } from "./smsCopy";

type Key = MsgKey;

function Bubble({ text, out, time }: { text: string; out?: boolean; time: string }) {
  return (
    <div className={cx("flex", out ? "justify-end" : "justify-start")}>
      <div className={cx("max-w-[85%] rounded-[10px] px-3 py-2 text-base", out ? "bg-accent-wash" : "border border-rule bg-raised")}>
        <p className="whitespace-pre-wrap">{text}</p>
        <p className={cx("mt-1 text-right text-xs", out ? "text-ink" : "text-muted")} lang="en">{time}</p>
      </div>
    </div>
  );
}

export default function Messages() {
  const { dt, day } = useReplay();
  const [lang, setLang] = useState<Lang>("hi");
  // Same household as the USSD menu and status page: a STOP sent there is reflected here.
  const hh = useHousehold();
  const home = hh.home;
  const isOut = optedOut(hh);
  const evQ = useEvents();
  const meta = useMeta();
  const ev = pickEvent(evQ.data ?? [], day?.date);
  const s = ev?.start ?? "18:30", e = ev ? eventEndLabel(ev) : "20:30";
  const d = day ? fmtDateLang(day.date, lang) : "–";
  const inverter = home === "inv";
  // Inverter owners: the example monthly credit. Capped homes: the modelled compensation from the economics
  // export when present; otherwise the message says the amount follows approval (never "₹—").
  const capped = meta.data?.household_compensation_month_rs;
  const rate = meta.data?.economics?.scenarios?.[dt?.scenario ?? ""]?.reliability_only?.household?.band_compensation_per_home_hour;
  const MINS = 185;
  const money = inverter ? rupees(64)
    : typeof capped === "number" && Number.isFinite(capped) ? rupees(capped)
    : typeof rate === "number" && Number.isFinite(rate) ? rupees((MINS / 60) * rate) // ₹ per home-hour on the band × hours (economics config)
    : null;
  const m = messages(lang, { s, e, d, mins: MINS, money, inverter, bandW: BAND_W });
  // The example meter trip happens inside the window (its midpoint, at most 45 min in), never before or after it.
  const tripAt = (() => {
    const ms = /^(\d{1,2}):(\d{2})$/.exec(s), me = /^(\d{1,2}):(\d{2})$/.exec(e);
    if (!ms) return s;
    const a = Number(ms[1]) * 60 + Number(ms[2]);
    let b = me ? Number(me[1]) * 60 + Number(me[2]) : a + 90;
    if (b <= a) b += 24 * 60;
    const t = (a + Math.min(45, Math.floor((b - a) / 2 / 5) * 5)) % (24 * 60);
    return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
  })();
  const flows: [Key, string, string][] = [
    ["dayahead", "Day-ahead notice", "Previous day, 7 pm"], ["start", "Start of window", clock12(s, "en")], ["trip", "Meter trip (if use goes over the band)", clock12(tripAt, "en")],
    ["end", "End of window", clock12(e, "en")], ["monthly", inverter ? "Monthly summary with credits (inverter owners)" : "Monthly summary with compensation (capped homes)", "1st of the month"],
  ];
  const deva = lang !== "en" ? "font-deva" : "";
  return (
    <main id="main" className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/operator" className="text-sm text-accent hover:underline">← Local operator app</Link>
          <h1 className="mt-1 text-xl">Household messages</h1>
          <p className="max-w-prose text-sm text-muted">Most low-income households will hear from SAANJH by WhatsApp, SMS or a voice call, not an app. Times below follow the replay day's evening shortfall on {dt?.id}.</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <SegmentedControl label="Household type" value={home} onValueChange={(v) => household.setHome(v as "inv" | "noinv")}
            options={[{ value: "inv", label: "With inverter" }, { value: "noinv", label: "Without inverter" }]} />
          <LangSwitch value={lang} onChange={setLang} options={LANGS} />
        </div>
      </div>
      <p className="text-xs text-muted"><StatusBadge status="warn" label="Translation" /> {REVIEW_NOTE}</p>
      {isOut && (
        <p role="status" data-testid="msgs-opted-out" className="rounded-ctl border border-l-4 border-rule border-l-warn px-3 py-2 text-sm">
          This household has sent STOP (USSD, status page or SMS). {inverter ? "Its inverter is no longer used; it still gets the essential band and these notices."
            : "It is out of the essential band: in load-shedding its power may be fully cut when its turn comes."} The reply it got is the last message below. START rejoins.
        </p>
      )}

      <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
        <PhoneFrame label="Chat messages (rendered mock-up, no app branding)">
          <div className={cx("flex flex-col gap-3 bg-sunken px-3 py-4", deva)} lang={lang} data-testid="chat">
            <p className="text-center text-xs text-muted" lang="en">SAANJH · {dt?.id}</p>
            {flows.map(([k, , time]) => <Bubble key={k} text={m[k].chat} time={time} />)}
            <Bubble out text="STOP" time="9:02 pm" />
            <Bubble text={m.stop.chat} time="9:02 pm" />
            <Bubble out text="HELP" time="9:05 pm" />
            <Bubble text={m.help.chat} time="9:05 pm" />
          </div>
        </PhoneFrame>

        <Panel title="SMS versions" className="xl:col-span-2">
          <p className="px-4 pt-3 text-xs text-muted">Hindi and Marathi SMS are Unicode (UCS-2): 70 characters fit in one SMS, 67 per part when split. English (GSM-7) fits 160, with "Rs" for ₹ (₹ is not in GSM-7). Messages over one SMS are flagged and cost more to send; the only one is the day-ahead notice to homes without an inverter, which must also warn that STOP means full cuts.</p>
          <div className="flex flex-col divide-y divide-[var(--rule)]">
            {[...flows, ["stop", "Reply to STOP", ""] as [Key, string, string], ["help", "Reply to HELP", ""] as [Key, string, string]].map(([k, label]) => {
              const info = smsInfo(m[k].sms);
              const over = info.parts > 1;
              return (
                <div key={k} className="flex flex-col gap-1 px-4 py-3" data-testid={`sms-${k}`} data-parts={info.parts}>
                  <div className="flex flex-wrap items-center justify-between gap-2 font-sans" lang="en">
                    <span className="text-sm font-semibold">{label}</span>
                    <span className={cx("num text-xs", over ? "text-warn" : "text-muted")}>
                      {info.len} / {info.single} characters · {info.unicode ? "Unicode" : "GSM-7"} · {info.parts} SMS{over ? " (sent as 2+ parts)" : ""}
                    </span>
                  </div>
                  <p className={cx("text-base", deva)} lang={lang}>{m[k].sms}</p>
                </div>
              );
            })}
          </div>
        </Panel>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Panel title="Reply keywords">
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 p-4 text-base">
            <dt className="font-semibold">STOP <span className="font-deva font-normal" lang="hi">(रोकें / थांबवा)</span></dt><dd className="m-0">Opt out, honoured from the next event at the latest. With an inverter: the relay and appliance control are disabled, and the essential band still applies. Without an inverter: the home leaves the essential band and may be fully disconnected (rotated) instead. The day-ahead SMS, the consent script and the status page say so <i>before</i> a home sends it; the reply says so again.</dd>
            <dt className="font-semibold">B750</dt><dd className="m-0">Homes without an inverter: ask for the 750 W band. In a deep shortfall the gateway may still lower it to 500 W.</dd>
            <dt className="font-semibold">START <span className="font-deva font-normal" lang="hi">(शुरू / सुरू)</span></dt><dd className="m-0">Join again.</dd>
            <dt className="font-semibold">HELP</dt><dd className="m-0">The local operator's number (बिजली सखी / सांझ दीदी) and how to complain.</dd>
            <dt className="font-semibold">COMPLAINT <span className="font-deva font-normal" lang="hi">(शिकायत / तक्रार)</span></dt><dd className="m-0">Opens a ticket for the local operator (follow-up within 24 hours) and the DISCOM call centre.</dd>
          </dl>
        </Panel>
        <Panel title="Voice call script for feature phones (IVR)">
          <ol className="flex list-decimal flex-col gap-2 py-4 pl-9 pr-4 text-base">
            <li>“Namaste. This is SAANJH for your electricity line {dt?.id}.”</li>
            <li data-testid="ivr-window">“Tomorrow, {clockRange(s, e, "en")}, power will be limited, not cut. Two fans, three bulbs, the fridge and phone charging will work.”</li>
            <li className="font-deva" lang="hi">Hindi: “कल {clockRange(s, e, "hi")} बिजली सीमित रहेगी, कटेगी नहीं।” Marathi: “उद्या {clockRange(s, e, "mr")} वीज मर्यादित राहील, बंद होणार नाही.”</li>
            <li>“Press 1 to hear this again. Press 2 to talk to your local operator. Press 9 to stop receiving these calls.”</li>
            <li>No key pressed: the call repeats once, then ends with “Thank you.”</li>
            <li>Language is chosen at enrolment; the call is recorded in Hindi, Marathi and English.</li>
          </ol>
        </Panel>
      </div>
      <p className="flex flex-wrap gap-4 text-sm">
        <Link to="/household/status" className="text-accent hover:underline">Open the household status page →</Link>
        <Link to="/household/ussd" className="text-accent hover:underline">Try the {USSD_CODE} USSD menu →</Link>
        <span className="text-muted">{USSD_CODE_NOTE}</span>
      </p>
    </main>
  );
}
