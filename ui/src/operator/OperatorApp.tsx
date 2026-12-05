import { BatteryCharging, CalendarClock, ClipboardList, Cloud, CloudOff, FileText, IndianRupee, Loader2, PhoneCall, RefreshCw, Wrench } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { pickEvent } from "../data/api";
import { useEvents, useHouseholds, useMeta } from "../data/hooks";
import { eventEndLabel } from "../data/lifecycle";
import { QueuedItem, useOfflineQueue } from "../data/offlineQueue";
import { useReplay } from "../data/replay";
import { StatusBadge } from "../design/data";
import { fmt } from "../design/format";
import { Button, cx, useToast } from "../design/primitives";
import { consentScript, fmtDateLang, Lang, LANGS, REVIEW_NOTE, rupees, t } from "../i18n";
import { USSD_CODE } from "../household/ussdCode";
import { LangSwitch, PhoneFrame } from "../pages/PhoneFrame";

type Tab = "today" | "enrol" | "install" | "battery" | "payouts";
const TABS: { key: Tab; Icon: typeof CalendarClock }[] = [
  { key: "today", Icon: CalendarClock }, { key: "enrol", Icon: ClipboardList }, { key: "install", Icon: Wrench },
  { key: "battery", Icon: BatteryCharging }, { key: "payouts", Icon: IndianRupee },
];
type Enqueue = (kind: QueuedItem["kind"], payload: Record<string, unknown>) => Promise<unknown>;

function Field({ id, label, hint, children }: { id: string; label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-base font-semibold">{label}</label>
      {children}
      {hint && <p id={`${id}-hint`} className="text-sm text-muted">{hint}</p>}
    </div>
  );
}
const input = "min-h-[48px] rounded-ctl border border-rule bg-raised px-3 text-md";

function Today({ lang }: { lang: Lang }) {
  const { dt, day, block } = useReplay();
  const toast = useToast();
  const evQ = useEvents();
  const hhQ = useHouseholds();
  const ev = pickEvent(evQ.data ?? [], day?.date);
  const critical = (hhQ.data ?? []).filter((h) => h.critical).slice(0, 4);
  const soc = day?.blocks[block]?.battery_soc_pct ?? day?.blocks[68]?.battery_soc_pct;
  return (
    <div className="flex flex-col gap-4">
      <section className="rounded-panel border border-rule p-4">
        <h2 className="text-sm text-muted">{t(lang, "next_window")}</h2>
        {ev ? <p className="num text-xl font-semibold" data-testid="op-next-window">{ev.start}–{eventEndLabel(ev)}</p> : <p className="text-md">–</p>}
        {day && <p className="text-sm text-muted">{fmtDateLang(day.date, lang)} · {dt?.id}</p>}
      </section>
      <section className="rounded-panel border border-rule p-4">
        <h2 className="mb-2 text-base font-semibold">{t(lang, "homes_to_call")}</h2>
        <ul className="flex flex-col divide-y divide-[var(--rule)]">
          {critical.map((h) => (
            <li key={h.id} className="flex min-h-[48px] items-center justify-between gap-2">
              <span><b className="font-semibold">{h.id}</b><br /><span className="text-sm text-muted">{t(lang, "critical")} · {h.band_w} W</span></span>
              <Button size="md" variant="secondary" icon={<PhoneCall size={16} />} aria-label={`${lang === "en" ? "Call" : lang === "hi" ? "कॉल करें" : "फोन करा"} ${h.id}`}
                onClick={() => toast({ title: h.id, body: lang === "en" ? "Demo call placed for an essential-load check." : lang === "hi" ? "ज़रूरी उपकरण की जाँच के लिए डेमो कॉल।" : "आवश्यक उपकरण तपासणीसाठी डेमो कॉल." })}>
                {lang === "en" ? "Call" : lang === "hi" ? "कॉल" : "फोन"}
              </Button>
            </li>
          ))}
        </ul>
      </section>
      <section className="grid grid-cols-2 gap-3">
        <div className="rounded-panel border border-rule p-4">
          <h2 className="text-sm text-muted">{t(lang, "battery_status")}</h2>
          <p className="num text-xl font-semibold">{fmt.int(soc)}%</p>
          <p className="text-sm text-muted">{t(lang, "charged")}</p>
        </div>
        <div className="rounded-panel border border-rule p-4">
          <h2 className="text-sm text-muted">{t(lang, "open_complaints")}</h2>
          <p className="num text-xl font-semibold">2</p>
          <p className="text-xs text-muted">{t(lang, "example_data")}</p>
        </div>
      </section>
    </div>
  );
}

function Enrol({ lang, enqueue }: { lang: Lang; enqueue: Enqueue }) {
  const toast = useToast();
  const [consent, setConsent] = useState(false);
  const [inverter, setInverter] = useState<"" | "yes" | "no">("");
  const [critical, setCritical] = useState(false);
  const [reason, setReason] = useState("");
  const [meter, setMeter] = useState("");
  const reset = () => { setConsent(false); setInverter(""); setCritical(false); setReason(""); setMeter(""); };
  return (
    <form className="flex flex-col gap-4" data-testid="enrol-form" onSubmit={async (e) => {
      e.preventDefault();
      if (!consent) { toast({ title: t(lang, "consent"), body: t(lang, "consent_read"), tone: "warn" }); return; }
      await enqueue("enrol", { meter, inverter: inverter === "yes", critical, reason, consent_language: lang });
      reset();
      toast({ title: t(lang, "enrolled"), body: t(lang, "enrolled_body") });
    }}>
      <fieldset className="flex flex-col gap-3 rounded-panel border border-rule p-4">
        <legend className="px-1 text-base font-semibold">{t(lang, "consent")}</legend>
        <details className="rounded-ctl bg-sunken p-3" open>
          <summary className="cursor-pointer text-base font-semibold">{t(lang, "consent_script_title")}</summary>
          <ol className="mt-2 flex list-decimal flex-col gap-1.5 pl-5 text-base">
            {consentScript(lang).map((line) => <li key={line}>{line}</li>)}
          </ol>
        </details>
        <label className="flex min-h-[48px] items-center gap-3 text-base">
          <input id="op-consent" type="checkbox" className="h-6 w-6 shrink-0" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          {t(lang, "consent_read")}
        </label>
        <Field id="op-consent-audio" label={t(lang, "record_consent")}>
          <input id="op-consent-audio" type="file" accept="audio/*" className="text-sm" />
        </Field>
      </fieldset>
      <Field id="op-meter" label={t(lang, "meter_no")}>
        <input id="op-meter" inputMode="numeric" className={input} placeholder="4291 0063 77" value={meter} onChange={(e) => setMeter(e.target.value)} />
      </Field>
      <Field id="op-tariff" label={t(lang, "tariff")} hint={t(lang, "tariff_hint")}>
        <input id="op-tariff" readOnly aria-readonly="true" aria-describedby="op-tariff-hint" className={cx(input, "bg-sunken text-muted")} value={t(lang, "tariff_pending")} />
      </Field>
      <fieldset className="flex flex-col gap-2">
        <legend className="text-base font-semibold">{t(lang, "has_inverter")}</legend>
        <div className="flex gap-3">
          {(["yes", "no"] as const).map((v) => (
            <label key={v} className={cx("flex min-h-[48px] flex-1 items-center justify-center gap-2 rounded-ctl border text-base", inverter === v ? "border-accent bg-accent-wash font-semibold" : "border-rule")}>
              <input type="radio" name="op-inverter" value={v} checked={inverter === v} onChange={() => setInverter(v)} />{t(lang, v)}
            </label>
          ))}
        </div>
      </fieldset>
      {inverter === "no" && <p className="rounded-ctl border border-rule bg-sunken px-3 py-2 text-base">{t(lang, "no_inverter_note")}</p>}
      {inverter === "yes" && (
        <Field id="op-nameplate" label={t(lang, "nameplate")}>
          <input id="op-nameplate" type="file" accept="image/*" capture="environment" className="text-sm" />
        </Field>
      )}
      <label className="flex min-h-[48px] items-center gap-3 text-base">
        <input id="op-critical" type="checkbox" className="h-6 w-6" checked={critical} onChange={(e) => setCritical(e.target.checked)} />
        {t(lang, "critical")}
      </label>
      {critical && (
        <Field id="op-critical-reason" label={t(lang, "critical_reason")}>
          <input id="op-critical-reason" className={input} value={reason} onChange={(e) => setReason(e.target.value)} />
        </Field>
      )}
      <p className="rounded-ctl border border-rule bg-sunken px-3 py-2 text-sm text-muted">
        {lang === "en" ? <>Households without a smartphone can check status or opt out any time with USSD <b className="text-ink">{USSD_CODE}</b> or SMS <b className="text-ink">STOP</b>.</>
          : lang === "hi" ? <>बिना स्मार्टफोन वाले घर कभी भी USSD <b className="text-ink">{USSD_CODE}</b> या SMS <b className="text-ink">STOP</b> से स्थिति देख सकते हैं या बाहर हो सकते हैं।</>
          : <>स्मार्टफोन नसलेली घरे कधीही USSD <b className="text-ink">{USSD_CODE}</b> किंवा SMS <b className="text-ink">STOP</b> वापरून स्थिती पाहू शकतात किंवा बाहेर पडू शकतात.</>}
      </p>
      <div className="flex flex-col gap-2">
        <Button type="submit" variant="primary" className="min-h-[48px]">{t(lang, "save_enrol")}</Button>
        <Button type="button" variant="secondary" icon={<FileText size={16} />} className="min-h-[44px]" onClick={() => window.print()}>
          {lang === "en" ? "Print enrolment slip" : lang === "hi" ? "नामांकन पर्ची छापें" : "नोंदणी पावती छापा"}
        </Button>
      </div>
    </form>
  );
}

/** Mains → relay → inverter, drawn so the wiring step needs no jargon. */
function WiringDiagram({ lang }: { lang: Lang }) {
  const words = lang === "hi" ? ["मेन", "रिले", "इन्वर्टर"] : lang === "mr" ? ["मेन", "रिले", "इन्व्हर्टर"] : ["Mains", "Relay", "Inverter"];
  return (
    <svg viewBox="0 0 280 48" className="ml-9 mt-1 h-auto w-[260px]" role="img" aria-label={words.join(" → ")}>
      {words.map((w, i) => (
        <g key={w}>
          <rect x={4 + i * 96} y={8} width={76} height={32} rx={4} fill="var(--surface-sunken)" stroke="var(--ink)" />
          <text x={42 + i * 96} y={29} textAnchor="middle" fontSize={13} fill="var(--ink)" style={{ fontFamily: "var(--font-deva)" }}>{w}</text>
          {i < 2 && <path d={`M${82 + i * 96} 24 h14 m-5 -5 l5 5 l-5 5`} stroke="var(--ink)" strokeWidth={1.5} fill="none" />}
        </g>
      ))}
    </svg>
  );
}

function Install({ lang, enqueue }: { lang: Lang; enqueue: Enqueue }) {
  const toast = useToast();
  const steps = ["step_isolate", "step_nc", "step_wire", "step_test", "step_photo"];
  const [done, setDone] = useState<boolean[]>(steps.map(() => false));
  const next = done.findIndex((d) => !d);
  return (
    <div className="flex flex-col gap-3">
      <h2 className="text-md font-semibold">{t(lang, "install_title")}</h2>
      <ol className="flex flex-col gap-2">
        {steps.map((s, i) => (
          <li key={s} className={cx("rounded-panel border p-3", i === next ? "border-accent" : "border-rule", i > next && next !== -1 && "opacity-60")}>
            <label className="flex min-h-[48px] items-start gap-3 text-base">
              <input type="checkbox" className="mt-1 h-6 w-6" checked={done[i]} disabled={i > next && next !== -1}
                onChange={(e) => setDone((d) => d.map((x, j) => (j === i ? e.target.checked : j > i ? false : x)))} />
              <span><span className="num mr-1 text-muted">{i + 1}.</span>{t(lang, s)}</span>
            </label>
            {(s === "step_wire" || s === "step_nc") && <WiringDiagram lang={lang} />}
            {s === "step_photo" && i === next && <input type="file" accept="image/*" capture="environment" className="ml-9 mt-1 text-sm" aria-label={t(lang, "step_photo")} />}
          </li>
        ))}
      </ol>
      <Button variant="primary" className="min-h-[48px]" disabled={next !== -1}
        onClick={async () => { await enqueue("install", { steps: steps.length }); setDone(steps.map(() => false)); toast({ title: t(lang, "install_done"), body: t(lang, "enrolled_body") }); }}>
        {t(lang, "record_install")}
      </Button>
    </div>
  );
}

function Battery({ lang }: { lang: Lang }) {
  const { day, block } = useReplay();
  const b = day?.blocks[block] ?? day?.blocks[68];
  return (
    <div className="grid grid-cols-2 gap-3">
      {[
        [t(lang, "battery_status"), `${fmt.int(b?.battery_soc_pct)}% ${t(lang, "charged")}`],
        [t(lang, "temperature"), "34 °C"],
        [t(lang, "alarms"), t(lang, "none")],
        [t(lang, "last_inspection"), fmtDateLang("2023-10-12", lang)],
        [t(lang, "next_maintenance"), fmtDateLang("2023-11-12", lang)],
        [t(lang, "power"), b ? (b.battery_kw >= 0 ? `${fmt.kw(b.battery_kw)} ↑` : `${fmt.kw(-b.battery_kw)} ↓`) : "–"],
      ].map(([k, v]) => (
        <div key={k} className="rounded-panel border border-rule p-3">
          <p className="text-sm text-muted">{k}</p><p className="num text-md font-semibold">{v}</p>
        </div>
      ))}
      <p className="col-span-2 text-xs text-muted">{t(lang, "example_data")}: {t(lang, "temperature")}, {t(lang, "last_inspection")}. {t(lang, "battery_status")}: SIMULATED.</p>
    </div>
  );
}

function Payouts({ lang }: { lang: Lang }) {
  const { dt } = useReplay();
  const hhQ = useHouseholds();
  const metaQ = useMeta();
  // Credits are for inverter owners only (they lend battery energy).
  const lenders = (hhQ.data ?? []).filter((h) => h.has_inverter && h.credits_year_rs > 0).sort((a, b) => b.credits_year_rs - a.credits_year_rs);
  const fee = metaQ.data?.economics?.scenarios?.[dt?.scenario ?? ""]?.reliability_only?.local_operator?.monthly_fee as number | undefined;
  return (
    <div className="flex flex-col gap-3" data-testid="payouts">
      <div className="rounded-panel border border-rule p-4">
        <p className="text-sm text-muted">{t(lang, "operator_fee")}</p>
        <p className="num text-xl font-semibold">{rupees(fee)}</p>
      </div>
      <h2 className="text-base font-semibold">{t(lang, "credits_month")}</h2>
      <ul className="flex flex-col divide-y divide-[var(--rule)] rounded-panel border border-rule">
        {lenders.slice(0, 12).map((h) => (
          <li key={h.id} className="flex min-h-[48px] items-center justify-between px-3">
            <span>{h.id}</span><span className="num font-semibold">{rupees(h.credits_year_rs / 12)}</span>
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted">{lang === "en" ? "Monthly credit = the household's simulated yearly credit divided by 12."
        : lang === "hi" ? "महीने का क्रेडिट = घर का साल भर का (सिमुलेटेड) क्रेडिट ÷ 12।" : "महिन्याचे क्रेडिट = घराचे वर्षभराचे (सिम्युलेटेड) क्रेडिट ÷ 12."}</p>
    </div>
  );
}

function SyncBadge({ lang, q }: { lang: Lang; q: ReturnType<typeof useOfflineQueue> }) {
  const n = q.items.length;
  const label = q.state === "offline" ? `${t(lang, "offline")} · ${n} ${t(lang, "waiting_sync")}`
    : q.state === "syncing" ? t(lang, "syncing")
    : q.state === "synced" ? t(lang, "synced")
    : `${n} ${t(lang, "waiting_sync")}`;
  return (
    <button onClick={() => void q.sync()} disabled={!q.online || !n} data-testid="sync-badge" data-state={q.state} data-queued={n}
      className="flex min-h-[36px] items-center gap-1 text-xs" aria-live="polite"
      title={q.error ?? undefined}>
      {q.state === "synced" ? <Cloud size={14} className="text-ok" aria-hidden />
        : q.state === "syncing" ? <Loader2 size={14} className="animate-spin" aria-hidden />
        : q.state === "offline" ? <CloudOff size={14} className="text-warn" aria-hidden />
        : <RefreshCw size={14} className="text-warn" aria-hidden />}
      {label}
    </button>
  );
}

export default function OperatorApp() {
  const { dt } = useReplay();
  const [tab, setTab] = useState<Tab>("today");
  const [lang, setLang] = useState<Lang>("hi");
  const q = useOfflineQueue();
  return (
    <main id="main" className="flex min-h-full flex-col items-center gap-4 px-4 py-6">
      <div className="flex w-full max-w-[392px] flex-wrap items-center justify-between gap-2">
        <Link to="/" className="text-sm text-accent hover:underline">← Operator console</Link>
        <div className="flex gap-3 text-sm">
          <Link to="/household/ussd" className="text-accent hover:underline">{USSD_CODE} USSD</Link>
          <Link to="/household/messages" className="text-accent hover:underline">Household messages →</Link>
        </div>
      </div>
      <h1 className="text-xl">Local operator app</h1>
      <PhoneFrame label="Local operator app (360 px). Works offline: changes are kept on the phone and sent when the network returns.">
        <div className={cx("flex flex-col", lang !== "en" && "font-deva")} lang={lang}>
          <header className="flex flex-col gap-2 border-b border-rule px-4 py-3">
            <div className="flex items-center justify-between">
              <span className="font-semibold" lang="en">SAANJH · {dt?.id ?? "DT-0423"}</span>
              <SyncBadge lang={lang} q={q} />
            </div>
            <LangSwitch value={lang} onChange={setLang} options={LANGS} />
          </header>
          <div className="px-4 py-4">
            {tab === "today" && <Today lang={lang} />}
            {tab === "enrol" && <Enrol lang={lang} enqueue={q.enqueue} />}
            {tab === "install" && <Install lang={lang} enqueue={q.enqueue} />}
            {tab === "battery" && <Battery lang={lang} />}
            {tab === "payouts" && <Payouts lang={lang} />}
          </div>
          <nav aria-label={lang === "en" ? "Operator sections" : lang === "hi" ? "ऑपरेटर के हिस्से" : "ऑपरेटर विभाग"} className="sticky bottom-0 grid grid-cols-5 border-t border-rule bg-raised">
            {TABS.map(({ key, Icon }) => (
              <button key={key} onClick={() => setTab(key)} aria-current={tab === key ? "page" : undefined}
                className={cx("flex min-h-[56px] flex-col items-center justify-center gap-0.5 text-xs", tab === key ? "font-semibold text-accent" : "text-muted")}>
                <Icon size={20} aria-hidden />{t(lang, key)}
              </button>
            ))}
          </nav>
        </div>
      </PhoneFrame>
      <p className="max-w-[392px] text-xs text-muted"><StatusBadge status="warn" label="Translation" /> {REVIEW_NOTE}</p>
    </main>
  );
}
