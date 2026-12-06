import { useState } from "react";
import { Link } from "react-router-dom";
import { pickEvent } from "../data/api";
import { useEvents, useMeta } from "../data/hooks";
import { eventEndLabel } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { Button, cx } from "../design/primitives";
import { clock12, Lang, LANGS, rupees, t } from "../i18n";
import { LangSwitch, PhoneFrame } from "../pages/PhoneFrame";
import { applianceList, APPLIANCES, BAND_W, bandListText, switchOffPlan, tripText } from "./appliances";
import { household, offBand, useHousehold } from "./householdState";

type Pending = null | "stop" | "start" | "b750" | "out";
type Done = null | "stop" | "start" | "b750" | "out";

export default function StatusPage() {
  const { day, dt } = useReplay();
  const [lang, setLang] = useState<Lang>("hi");
  // Shared with the USSD menu and the SMS view: a STOP sent there shows here, and the other way round.
  const hh = useHousehold();
  const hasInverter = hh.home === "inv";
  const optedOut = hasInverter ? hh.invOptedOut : hh.noinvBand === "out";
  const band = !hasInverter && hh.noinvBand === 750 ? 750 : BAND_W;
  const outOfBand = offBand(hh);
  const [on, setOn] = useState<Record<string, boolean>>({ fan: true, light: true, fridge: true, phone: true });
  const [pending, setPending] = useState<Pending>(null);
  const [done, setDone] = useState<Done>(null);
  const evQ = useEvents();
  const meta = useMeta();
  const ev = pickEvent(evQ.data ?? [], day?.date);
  const until = ev ? eventEndLabel(ev) : "20:30";
  const used = APPLIANCES.filter((a) => on[a.key]).reduce((s, a) => s + a.w, 0);
  const over = used > band;
  // Advice that actually gets under the band (greedy), not just "turn off the biggest thing".
  const offPlan = switchOffPlan(on, band);
  const deva = lang !== "en" ? "font-deva" : "";
  // Modelled compensation for capped homes, from the economics export. Unknown: the amount line is hidden (never "₹—").
  const compRaw = meta.data?.household_compensation_month_rs;
  const comp = typeof compRaw === "number" && Number.isFinite(compRaw) ? compRaw : null;
  // The rate from config/economics.yaml (₹ per home-hour on the band), exported in meta.economics.
  const rateRaw = meta.data?.economics?.scenarios?.[dt?.scenario ?? ""]?.reliability_only?.household?.band_compensation_per_home_hour;
  const rate = typeof rateRaw === "number" && Number.isFinite(rateRaw) ? rateRaw : null;
  const switchHome = (inv: boolean) => { household.setHome(inv ? "inv" : "noinv"); setPending(null); setDone(null); };
  const confirm = () => {
    if (pending === "stop" || pending === "out") household.stop();
    if (pending === "start") household.start();
    if (pending === "b750") household.setBand(750);
    setDone(pending);
    setPending(null);
  };
  const doneText = done === "stop" ? t(lang, "stop_done") : done === "start" ? t(lang, "start_done")
    : done === "b750" ? t(lang, "choice_750_done") : done === "out" ? t(lang, "choice_out_done") : "";
  const beforeText = pending === "stop" ? t(lang, "stop_before") : pending === "start" ? t(lang, hasInverter ? "start_before" : "start_before_noinv")
    : pending === "b750" ? t(lang, "choice_750_before") : pending === "out" ? t(lang, "choice_out_before") : "";

  return (
    <main id="main" className="flex min-h-full flex-col items-center gap-4 px-4 py-6">
      <Link to="/household/messages" className="self-center text-sm text-accent hover:underline">← Household messages</Link>
      <h1 className="text-xl">Household status page</h1>
      <div className="flex flex-wrap items-center justify-center gap-2 text-sm" role="radiogroup" aria-label="Household type (demo)">
        <span className="text-muted">Demo household:</span>
        <button role="radio" aria-checked={hasInverter} onClick={() => switchHome(true)}
          className={cx("min-h-[36px] rounded-ctl border px-3", hasInverter ? "border-accent bg-accent-wash font-semibold" : "border-rule")}>With inverter</button>
        <button role="radio" aria-checked={!hasInverter} onClick={() => switchHome(false)}
          className={cx("min-h-[36px] rounded-ctl border px-3", !hasInverter ? "border-accent bg-accent-wash font-semibold" : "border-rule")}>Without inverter</button>
      </div>
      <PhoneFrame label="Household status page (360 px, under 150 KB of its own content)">
        <div className={cx("flex flex-col gap-4 px-4 py-5", deva)} lang={lang} data-testid="status-page">
          <LangSwitch value={lang} onChange={setLang} options={LANGS} />
          <section className="rounded-panel border-2 border-ok p-4">
            <p className="text-xl font-semibold text-ink">{t(lang, "home_on")}</p>
            <p className="mt-1 text-md text-ink">
              {lang === "en" ? `${t(lang, "essentials_until")} ${clock12(until, lang)}.`
                : `${clock12(until, lang)}${lang === "hi" ? " बजे" : ""} ${t(lang, "essentials_until")}${lang === "mr" ? "." : "।"}`}
            </p>
          </section>
          <section>
            <h2 className="mb-2 text-md font-semibold">{t(lang, "what_fits")} (<span className="num">{band} W</span>)</h2>
            <p className="mb-2 text-sm text-muted">{bandListText(lang, band)}</p>
            <div className="flex flex-wrap gap-2">
              {APPLIANCES.map((a) => (
                <button key={a.key} onClick={() => setOn((o) => ({ ...o, [a.key]: !o[a.key] }))} aria-pressed={!!on[a.key]}
                  className={cx("min-h-[44px] rounded-full border px-3 text-base", on[a.key] ? "border-accent bg-accent-wash font-semibold" : "border-rule")}>
                  {a[lang]} · <span className="num">{a.w} W</span>
                </button>
              ))}
            </div>
            <div className="mt-3 h-3 w-full rounded-full bg-sunken" role="meter" aria-valuemin={0} aria-valuemax={band} aria-valuenow={used}
              aria-label={lang === "en" ? "Power in use" : lang === "hi" ? "चल रही बिजली" : "वापरात असलेली वीज"}>
              <div className={cx("h-3 rounded-full", over ? "bg-alarm" : "bg-ok")} style={{ width: `${Math.min(100, (used / band) * 100)}%` }} />
            </div>
            <p className={cx("num mt-1 text-md font-semibold", over ? "text-alarm" : "text-ok")} data-testid="band-use">
              {used} W / {band} W {over ? (lang === "en" ? "– too much, the meter may trip" : lang === "hi" ? "– ज़्यादा है, मीटर बंद हो सकता है" : "– जास्त आहे, मीटर बंद होऊ शकतो") : "✓"}
            </p>
          </section>
          {outOfBand ? (
            <section className="rounded-panel border border-alarm p-4" data-testid="trip-box">
              <p className="text-base">{t(lang, "choice_out_done")}</p>
            </section>
          ) : (
            <section className={cx("rounded-panel border p-4", over ? "border-alarm" : "border-rule")} aria-live="polite" data-testid="trip-box">
              <h2 className="text-base font-semibold">{t(lang, "trip_title")}</h2>
              <p className="mt-1 text-base">
                {over ? tripText(lang, applianceList(offPlan, lang), band, "if") : t(lang, "within_band")}
              </p>
            </section>
          )}

          {hasInverter ? (
            <>
              {!optedOut && (
                <section className="rounded-panel border border-rule p-4">
                  <p className="text-base">{t(lang, "battery_kept")}</p>
                  <p className="mt-2 text-sm text-muted">{t(lang, "credits")}: <span className="num">{rupees(64)}</span> ({t(lang, "example_data")})</p>
                </section>
              )}
              <section className="rounded-panel border border-rule p-4" data-testid="stop-section">
                <h2 className="text-base font-semibold">{optedOut ? t(lang, "start_button") : t(lang, "stop_title")}</h2>
                {done ? <p className="mt-1 text-base font-semibold text-ok" role="status">{doneText}</p>
                  : pending ? (
                    <div className="mt-1 flex flex-col gap-2">
                      <p className="text-base">{beforeText}</p>
                      <div className="flex gap-2">
                        <Button variant={pending === "stop" ? "destructive" : "primary"} onClick={confirm}>{t(lang, "confirm")}</Button>
                        <Button variant="secondary" onClick={() => setPending(null)}>{t(lang, "cancel")}</Button>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-1 flex flex-col gap-2">
                      {!optedOut && <p className="text-base">{t(lang, "stop_before")}</p>}
                      <Button variant={optedOut ? "primary" : "secondary"} onClick={() => setPending(optedOut ? "start" : "stop")}>
                        {optedOut ? t(lang, "start_button") : t(lang, "stop_button")}
                      </Button>
                    </div>
                  )}
                {done && <Button className="mt-2" size="sm" variant="quiet" onClick={() => setDone(null)}>{t(lang, "ok")}</Button>}
              </section>
            </>
          ) : (
            <>
              {!optedOut && (
                <section className="rounded-panel border border-rule p-4" data-testid="compensation">
                  <p className="text-base">{t(lang, "compensation")}</p>
                  {comp != null && <p className="mt-1 text-base" data-testid="compensation-amount">{t(lang, "compensation_amount")}: <b className="num">{rupees(comp)}</b> ({t(lang, "example_data")})</p>}
                  {comp == null && rate != null && (
                    <p className="mt-1 text-base" data-testid="compensation-rate">
                      {lang === "en" ? <>Modelled rate: <b className="num">{rupees(rate)}</b> per hour on the band</>
                        : lang === "hi" ? <>अनुमानित दर: सीमा पर हर घंटे <b className="num">{rupees(rate)}</b></>
                        : <>अंदाजे दर: मर्यादेवर प्रत्येक तासाला <b className="num">{rupees(rate)}</b></>}
                    </p>
                  )}
                  <p className="mt-1 text-sm text-muted">{t(lang, "compensation_note")}</p>
                </section>
              )}
              <section className="rounded-panel border border-rule p-4" data-testid="choice-section">
                <h2 className="text-base font-semibold">{t(lang, "choice_title")}</h2>
                {done ? <p className="mt-1 text-base font-semibold" role="status">{doneText}</p>
                  : pending ? (
                    <div className="mt-1 flex flex-col gap-2">
                      <p className="text-base">{beforeText}</p>
                      <div className="flex gap-2">
                        <Button variant={pending === "out" ? "destructive" : "primary"} onClick={confirm}>{t(lang, "confirm")}</Button>
                        <Button variant="secondary" onClick={() => setPending(null)}>{t(lang, "cancel")}</Button>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-2 flex flex-col gap-2">
                      {!optedOut && <p className="text-sm" data-testid="stop-noinv-warning">{t(lang, "stop_noinv_warning")}</p>}
                      {band !== 750 && !optedOut && <Button variant="secondary" onClick={() => setPending("b750")}>{t(lang, "choice_750")}</Button>}
                      {!optedOut && <Button variant="secondary" onClick={() => setPending("out")}>{t(lang, "choice_out")}</Button>}
                      {(optedOut || band === 750) && <Button variant="primary" onClick={() => setPending("start")}>{t(lang, "start_button")}</Button>}
                    </div>
                  )}
                {done && <Button className="mt-2" size="sm" variant="quiet" onClick={() => setDone(null)}>{t(lang, "ok")}</Button>}
              </section>
            </>
          )}
        </div>
      </PhoneFrame>
    </main>
  );
}
