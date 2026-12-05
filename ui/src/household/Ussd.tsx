import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { pickEvent } from "../data/api";
import { useEvents } from "../data/hooks";
import { eventEndLabel } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { Panel, StatusBadge } from "../design/data";
import { Button, cx, SegmentedControl } from "../design/primitives";
import { fmtDateLang, Lang, LANGS, REVIEW_NOTE } from "../i18n";
import { LangSwitch, PhoneFrame } from "../pages/PhoneFrame";
import { BAND_W } from "./appliances";
import { household, HomeType, useHousehold } from "./householdState";
import { USSD_CODE, USSD_CODE_NOTE, USSD_TIMEOUT_S } from "./ussdCode";
import { Choice, USSD_SCREEN_MAX, ussdCopy } from "./ussdCopy";

type Screen = "home" | "supply" | "shortfall" | "band" | "problem" | "problem_confirm" | "problem_done"
  | "opt_menu" | "opt_before" | "opt_after" | "lang" | "timeout";

function Opt({ n, children, onClick }: { n: string; children: React.ReactNode; onClick: () => void }) {
  return (
    <li>
      <button type="button" onClick={onClick}
        className="w-full rounded-ctl border border-rule px-3 py-1.5 text-left text-sm hover:border-accent hover:bg-accent-wash">
        <span className="num mr-2 font-semibold">{n}.</span>{children}
      </button>
    </li>
  );
}

export default function Ussd() {
  const { dt, day } = useReplay();
  const [lang, setLang] = useState<Lang>("hi");
  const [screen, setScreen] = useState<Screen>("home");
  const [page, setPage] = useState(0);
  const hh = useHousehold();
  const [reason, setReason] = useState(0);
  const [choice, setChoice] = useState<Choice>("stop");
  const [left, setLeft] = useState(USSD_TIMEOUT_S);
  const [touch, setTouch] = useState(0);

  const evQ = useEvents();
  const ev = pickEvent(evQ.data ?? [], day?.date);
  const dtId = dt?.id ?? "DT-0423";
  const copy = ussdCopy(lang, {
    home: hh.home, invOptedOut: hh.invOptedOut, noinvBand: hh.noinvBand, start: ev?.start ?? "–", end: ev ? eventEndLabel(ev) : "–",
    dateLabel: day ? fmtDateLang(day.date, lang) : "–", hasEvent: !!ev, bandW: ev?.plan?.lowest_band_w ?? BAND_W,
  });

  // Operators drop an idle USSD session after ~180 s; any key press restarts the countdown.
  useEffect(() => {
    if (screen === "timeout") return;
    setLeft(USSD_TIMEOUT_S);
    const id = window.setInterval(() => setLeft((s) => Math.max(0, s - 1)), 1000);
    return () => window.clearInterval(id);
  }, [touch, screen]);
  useEffect(() => { if (left === 0 && screen !== "timeout") setScreen("timeout"); }, [left, screen]);
  const go = (s: Screen) => { setScreen(s); setPage(0); setLeft(USSD_TIMEOUT_S); setTouch((x) => x + 1); };
  const pick = (c: Choice) => { setChoice(c); go("opt_before"); };
  // STOP / START / band choices go to the shared household state, so the status page and SMS view agree.
  const commit = () => {
    if (choice === "stop" || choice === "out") household.stop();
    else if (choice === "start") household.start();
    else if (choice === "b500") household.setBand(500);
    else if (choice === "b750") household.setBand(750);
    go("opt_after");
  };
  const changeHome = (h: HomeType) => { household.setHome(h); go("home"); };

  const pages: string[] = (() => {
    switch (screen) {
      case "supply": return copy.supply;
      case "shortfall": return copy.shortfall;
      case "band": return copy.band;
      case "problem_confirm": return [copy.problemConfirm(copy.reasons[reason])];
      case "problem_done": return [copy.problemDone];
      case "opt_before": return copy.before[choice];
      case "opt_after": return [copy.after[choice]];
      case "timeout": return [copy.timeout];
      default: return [""];
    }
  })();
  const body = pages[Math.min(page, pages.length - 1)];
  const morePages = page < pages.length - 1;
  const deva = lang !== "en" ? "font-deva" : "";
  // Option 5: inverter homes STOP or START directly; homes without an inverter get the band menu (with START when out).
  const option5 = () => {
    if (hh.home === "inv") pick(hh.invOptedOut ? "start" : "stop");
    else if (hh.noinvBand === "out") pick("start");
    else go("opt_menu");
  };

  return (
    <main id="main" className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/household/messages" className="text-sm text-accent hover:underline">← Household messages</Link>
          <h1 className="mt-1 text-xl">USSD menu: {USSD_CODE} feature-phone menu</h1>
          <p className="max-w-prose text-sm text-muted">
            Interactive USSD fallback for households without smartphones or mobile data. Event window follows the replay day on {dtId}
            {!ev ? " (no shortfall on this replay day)." : "."} {USSD_CODE_NOTE} Choices made here also show on the status page and in the SMS view.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <SegmentedControl label="Household type" value={hh.home} onValueChange={(v) => changeHome(v as HomeType)}
            options={[{ value: "inv", label: "With inverter" }, { value: "noinv", label: "Without inverter" }]} />
          <LangSwitch value={lang} onChange={(l) => { setLang(l); setLeft(USSD_TIMEOUT_S); setTouch((x) => x + 1); }} options={LANGS} />
        </div>
      </div>

      <p className="text-xs text-muted"><StatusBadge status="warn" label="Translation" /> {REVIEW_NOTE}</p>

      <div className="grid gap-6 md:grid-cols-2">
        <PhoneFrame label={`${USSD_CODE} USSD session (feature-phone screen)`}>
          <div className={cx("flex min-h-[360px] flex-col justify-between bg-sunken p-4", deva)} lang={lang} data-testid="ussd-screen" data-screen={screen}>
            <div className="rounded-[10px] border border-rule bg-raised p-4 shadow-sm">
              <div className="mb-2 flex items-center justify-between border-b border-rule pb-2" lang="en">
                <span className="num text-xs font-semibold text-accent">{USSD_CODE} USSD · {dtId}</span>
                <span className="num text-xs text-muted" data-testid="ussd-timeout" aria-live="off">
                  {screen === "timeout" ? "Session ended" : `Session ends in ${left} s`}
                </span>
              </div>

              {screen === "home" ? (
                <div className="flex flex-col gap-2">
                  <p className="text-sm font-semibold">{copy.title}</p>
                  <ul className="flex flex-col gap-1.5" data-testid="ussd-menu">
                    {copy.items.map(([num, label], idx) => (
                      <Opt key={num} n={num} onClick={() => {
                        const target: Screen[] = ["supply", "shortfall", "band", "problem", "opt_menu", "lang"];
                        if (idx === 4) option5();
                        else go(target[idx]);
                      }}>{label}</Opt>
                    ))}
                  </ul>
                </div>
              ) : screen === "problem" ? (
                <div className="flex flex-col gap-2">
                  <p className="text-sm font-semibold">{copy.problemPrompt}</p>
                  <ul className="flex flex-col gap-1.5">
                    {copy.reasons.map((r, i) => <Opt key={r} n={String(i + 1)} onClick={() => { setReason(i); go("problem_confirm"); }}>{r}</Opt>)}
                  </ul>
                  <Button size="sm" variant="secondary" onClick={() => go("home")}>{copy.back}</Button>
                </div>
              ) : screen === "opt_menu" ? (
                <div className="flex flex-col gap-2">
                  <p className="text-sm font-semibold">{copy.optMenu}</p>
                  <ul className="flex flex-col gap-1.5">
                    {copy.optItems.map(([c, label], i) => <Opt key={c} n={String(i + 1)} onClick={() => pick(c)}>{label}</Opt>)}
                  </ul>
                  <Button size="sm" variant="secondary" onClick={() => go("home")}>{copy.back}</Button>
                </div>
              ) : screen === "lang" ? (
                <div className="flex flex-col gap-2">
                  <p className="text-sm font-semibold">{copy.langTitle}</p>
                  <ul className="flex flex-col gap-1.5">
                    {LANGS.map((l, i) => <Opt key={l.value} n={String(i + 1)} onClick={() => { setLang(l.value); go("home"); }}><span lang={l.value}>{l.label}</span></Opt>)}
                  </ul>
                  <Button size="sm" variant="secondary" onClick={() => go("home")}>{copy.back}</Button>
                </div>
              ) : (
                <div className="flex flex-col gap-3">
                  <p className="text-sm leading-relaxed" data-testid="ussd-body">{body}</p>
                  <p className="num text-xs text-muted" lang="en">
                    {[...body].length} characters{pages.length > 1 ? ` · screen ${page + 1} of ${pages.length}` : ""}
                  </p>
                  {morePages ? (
                    <div className="flex flex-wrap gap-2">
                      <Button size="sm" variant="primary" onClick={() => { setPage((p) => p + 1); setTouch((x) => x + 1); }}>{copy.next}</Button>
                    </div>
                  ) : (
                    <>
                      {screen === "problem_confirm" && (
                        <div className="flex flex-wrap gap-2">
                          <Button size="sm" variant="primary" onClick={() => go("problem_done")}>{copy.confirm}</Button>
                          <Button size="sm" variant="secondary" onClick={() => go("problem")}>{copy.back}</Button>
                        </div>
                      )}
                      {screen === "opt_before" && (
                        <div className="flex flex-wrap gap-2">
                          <Button size="sm" variant={choice === "stop" || choice === "out" ? "destructive" : "primary"} onClick={commit}>{copy.confirm}</Button>
                          <Button size="sm" variant="secondary" onClick={() => go(hh.home === "inv" || choice === "start" ? "home" : "opt_menu")}>{copy.back}</Button>
                        </div>
                      )}
                      {screen === "timeout"
                        ? <Button size="sm" variant="primary" onClick={() => go("home")}><span lang="en">Dial {USSD_CODE} again</span></Button>
                        : screen !== "opt_before" && screen !== "problem_confirm" && <Button size="sm" variant="secondary" onClick={() => go("home")}>{copy.mainMenu}</Button>}
                    </>
                  )}
                </div>
              )}
            </div>
            <p className="mt-3 text-center text-xs text-muted" lang="en" data-testid="ussd-footer">
              Limits: a USSD screen shows about {USSD_SCREEN_MAX} Unicode characters (Hindi/Marathi), so longer screens are split; an SMS holds
              {" "}70 Unicode characters (67 per part when split), or 160 in English (GSM-7).
            </p>
          </div>
        </PhoneFrame>

        <Panel title="Why USSD matters for equity">
          <div className="flex flex-col gap-3 p-4 text-sm text-muted">
            <p>
              <b className="text-ink">Zero data-plan requirement:</b> USSD runs over the GSM signalling channel on basic
              feature phones even when a household has zero mobile data balance or no smartphone.
            </p>
            <p>
              <b className="text-ink">A real choice for homes without an inverter:</b> option 5 lets them stay on 500 W, ask for 750 W, or
              leave the essential band, and rejoin (START) from the same option. Each choice shows its consequence before it is confirmed:
              leaving the band means full cuts when the home's turn comes.
            </p>
            <p>
              <b className="text-ink">Session timeout:</b> telecom operators end an idle USSD session after about {USSD_TIMEOUT_S} seconds; the simulator
              shows the countdown, and every reply keeps the most important line first.
            </p>
            <p>
              <b className="text-ink">Next links:</b>{" "}
              <Link to="/household/status" className="text-accent underline">Household status page</Link> ·{" "}
              <Link to="/operator" className="text-accent underline">Local operator app</Link>
            </p>
          </div>
        </Panel>
      </div>
    </main>
  );
}
