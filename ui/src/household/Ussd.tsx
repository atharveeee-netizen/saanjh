import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, pickEvent } from "../data/api";
import { useReplay } from "../data/replay";
import { Panel, StatusBadge } from "../design/data";
import { fmtDate } from "../design/format";
import { Button, cx } from "../design/primitives";
import { Lang, LANGS, REVIEW_NOTE, t } from "../i18n";
import { LangSwitch, PhoneFrame } from "../pages/PhoneFrame";

type Screen = "home" | "supply" | "shortfall" | "band" | "problem" | "stop" | "lang";

interface UssdText {
  title: string;
  items: [string, string][];
  screens: Record<Exclude<Screen, "home">, { heading: string; body: string }>;
  back: string;
  smsNote: string;
}

function getUssdCopy(lang: Lang, dtId: string, start: string, end: string, dateLabel: string, hasEvent: boolean, optedOut: boolean, bandW: number): UssdText {
  const sourceNote = hasEvent ? `${dateLabel} (${dtId})` : "Demo state (no live event)";
  if (lang === "hi") {
    return {
      title: `SAANJH *123# (${dtId})`,
      items: [
        ["1", "मेरी बिजली स्थिति"],
        ["2", "अगली कमी की अवधि"],
        ["3", `मेरी ${bandW}W सीमा`],
        ["4", "शिकायत दर्ज करें"],
        ["5", optedOut ? "SAANJH फिर शुरू करें" : "SAANJH बंद करें (STOP)"],
        ["6", "भाषा / Language"],
      ],
      screens: {
        supply: {
          heading: "1. मेरी बिजली स्थिति",
          body: `आपका घर चालू है। ${optedOut ? "इन्वर्टर सहायता बंद है।" : "70% इन्वर्टर रिजर्व सुरक्षित।"} (${sourceNote})`,
        },
        shortfall: {
          heading: "2. अगली कमी की अवधि",
          body: `SAANJH: ${start}-${end} को ${bandW}W तक बिजली। पंखा, बत्ती, फ्रिज चलेंगे। (${sourceNote})`,
        },
        band: {
          heading: `3. मेरी ${bandW}W सीमा`,
          body: `${bandW}W में 2 पंखे, 3 LED बत्ती, 1 फ्रिज और फोन चार्जिंग चलते हैं। गीज़र/प्रेस न चलाएँ।`,
        },
        problem: {
          heading: "4. शिकायत दर्ज",
          body: `टिकट दर्ज हुआ (#TKT-104)। स्थानीय ऑपरेटर 24 घंटे में संपर्क करेगा। (${dtId})`,
        },
        stop: {
          heading: "5. इन्वर्टर सहमति",
          body: optedOut
            ? "स्थिति: बंद (STOP)। फिर जुड़ने के लिए नीचे बटन दबाएँ या START भेजें।"
            : "स्थिति: सक्रिय। अगली कमी से आपका इन्वर्टर नहीं लिया जाएगा; 500W सुरक्षा जारी रहेगी।",
        },
        lang: {
          heading: "6. भाषा चुनें",
          body: "1. English  2. हिंदी  3. मराठी",
        },
      },
      back: "0. मुख्य मेनू",
      smsNote: "मुख्य *123# उत्तर <=160 अक्षरों के SMS में फिट होते हैं।",
    };
  }
  if (lang === "mr") {
    return {
      title: `SAANJH *123# (${dtId})`,
      items: [
        ["1", "माझी वीज स्थिती"],
        ["2", "पुढील तुटवड्याची वेळ"],
        ["3", `माझी ${bandW}W मर्यादा`],
        ["4", "तक्रार नोंदवा"],
        ["5", optedOut ? "SAANJH पुन्हा सुरू करा" : "SAANJH थांबवा (STOP)"],
        ["6", "भाषा / Language"],
      ],
      screens: {
        supply: {
          heading: "1. माझी वीज स्थिती",
          body: `तुमचे घर सुरू आहे. ${optedOut ? "इन्व्हर्टर सहभाग बंद आहे." : "70% बॅटरी राखीव सुरक्षित."} (${sourceNote})`,
        },
        shortfall: {
          heading: "2. पुढील तुटवड्याची वेळ",
          body: `SAANJH: ${start}-${end} वीज ${bandW}W पर्यंत. पंखा, दिवे, फ्रिज चालतील. (${sourceNote})`,
        },
        band: {
          heading: `3. माझी ${bandW}W मर्यादा`,
          body: `${bandW}W मध्ये 2 पंखे, 3 LED दिवे, 1 फ्रिज आणि फोन चार्जिंग चालते. गिझर/इस्त्री टाळा.`,
        },
        problem: {
          heading: "4. तक्रार नोंदणी",
          body: `तक्रार नोंदवली (#TKT-104). स्थानिक ऑपरेटर 24 तासांत संपर्क करेल. (${dtId})`,
        },
        stop: {
          heading: "5. इन्व्हर्टर संमती",
          body: optedOut
            ? "स्थिती: बंद (STOP). पुन्हा जोडण्यासाठी खाली क्लिक करा किंवा START पाठवा."
            : "स्थिती: सक्रिय. पुढील तुटवड्यापासून इन्व्हर्टर वापरला जाणार नाही.",
        },
        lang: {
          heading: "6. भाषा निवडा",
          body: "1. English  2. हिंदी  3. मराठी",
        },
      },
      back: "0. मुख्य मेनू",
      smsNote: "मुख्य *123# संदेश 160 अक्षरांच्या मर्यादेत बसतात.",
    };
  }
  return {
    title: `SAANJH *123# (${dtId})`,
    items: [
      ["1", "My supply"],
      ["2", "Next shortfall"],
      ["3", `My band (${bandW} W)`],
      ["4", "Report a problem"],
      ["5", optedOut ? "Rejoin SAANJH (START)" : "Stop SAANJH (STOP)"],
      ["6", "Language"],
    ],
    screens: {
      supply: {
        heading: "1. My supply",
        body: `Power is ON. ${optedOut ? "Inverter sharing opted out." : "70% inverter reserve locked."} Source: ${sourceNote}.`,
      },
      shortfall: {
        heading: "2. Next shortfall",
        body: `SAANJH: ${start}-${end} limited to ${bandW}W. Fans, lights, fridge & phone stay ON. (${sourceNote})`,
      },
      band: {
        heading: "3. My band",
        body: `${bandW}W covers essential fans, LED lights, fridge and phone charging. Avoid geyser or iron during shortfall.`,
      },
      problem: {
        heading: "4. Report a problem",
        body: `Ticket #TKT-104 logged for ${dtId}. Local operator calls back within 24 h.`,
      },
      stop: {
        heading: "5. Opt-out / Rejoin",
        body: optedOut
          ? "You opted out (STOP). Inverter sharing disabled; essential band still protects DT."
          : "You are enrolled. Pressing Stop disables inverter sharing from next event.",
      },
      lang: {
        heading: "6. Language",
        body: "Choose: 1. English  2. Hindi  3. Marathi",
      },
    },
    back: "0. Main menu",
    smsNote: "Core *123# replies fit within a 160-character feature-phone screen / SMS.",
  };
}

export default function Ussd() {
  const { dt, day } = useReplay();
  const [lang, setLang] = useState<Lang>("hi");
  const [screen, setScreen] = useState<Screen>("home");
  const [optedOut, setOptedOut] = useState(false);

  const evQ = useQuery({ queryKey: ["events", dt?.id], queryFn: () => api.events(dt!.id), enabled: !!dt });
  const ev = pickEvent(evQ.data ?? [], day?.date);
  const dtId = dt?.id ?? "DT-0423";
  const start = ev?.start ?? "18:30";
  const end = ev?.end ?? "20:30";
  const bandW = ev?.plan?.lowest_band_w ?? 500;
  const dateLabel = day ? fmtDate(day.date) : "Demo day";
  const copy = getUssdCopy(lang, dtId, start, end, dateLabel, Boolean(ev), optedOut, bandW);

  const routeMap: Screen[] = ["supply", "shortfall", "band", "problem", "stop", "lang"];
  const deva = lang !== "en" ? "font-deva" : "";

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/household/messages" className="text-sm text-accent hover:underline">← Household messages</Link>
          <h1 className="mt-1 text-xl">{t(lang, "ussd_menu")}: *123# feature-phone menu</h1>
          <p className="max-w-prose text-sm text-muted">
            Interactive USSD fallback for households without smartphones or mobile data. Event window follows the replay day on {dtId}
            {!ev ? " (labelled demo state when no shortfall event is selected)." : "."}
          </p>
        </div>
        <LangSwitch value={lang} onChange={setLang} options={LANGS} />
      </div>

      <p className="text-xs text-muted"><StatusBadge status="warn" label="Translation" /> {REVIEW_NOTE}</p>

      <div className="grid gap-6 md:grid-cols-2">
        <PhoneFrame label="*123# USSD session (feature-phone screen)">
          <div className={cx("flex min-h-[360px] flex-col justify-between bg-sunken p-4", deva)} lang={lang}>
            <div className="rounded-[10px] border border-rule bg-raised p-4 shadow-sm">
              <div className="mb-2 flex items-center justify-between border-b border-rule pb-2">
                <span className="num text-xs font-semibold text-accent">*123# USSD</span>
                <span className="text-xs text-muted">{ev ? "Replay event" : "Demo state"}</span>
              </div>

              {screen === "home" ? (
                <div className="flex flex-col gap-2">
                  <p className="text-sm font-semibold">{copy.title}</p>
                  <ul className="flex flex-col gap-1.5">
                    {copy.items.map(([num, label], idx) => (
                      <li key={num}>
                        <button
                          type="button"
                          onClick={() => setScreen(routeMap[idx])}
                          className="w-full rounded-ctl border border-rule px-3 py-1.5 text-left text-sm hover:border-accent hover:bg-accent-wash"
                        >
                          <span className="num mr-2 font-semibold">{num}.</span>{label}
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <div className="flex flex-col gap-3">
                  <p className="text-sm font-semibold">{copy.screens[screen].heading}</p>
                  <p className="text-sm leading-relaxed">{copy.screens[screen].body}</p>
                  <p className="num text-xs text-muted">
                    {copy.screens[screen].body.length} chars
                  </p>
                  {screen === "stop" && (
                    <Button size="sm" variant={optedOut ? "primary" : "destructive"} onClick={() => setOptedOut((x) => !x)}>
                      {optedOut ? "Send START (Rejoin)" : "Confirm STOP (Opt out)"}
                    </Button>
                  )}
                  {screen === "lang" && (
                    <div className="flex flex-wrap gap-2">
                      {LANGS.map((l) => (
                        <Button key={l.value} size="sm" variant={lang === l.value ? "primary" : "secondary"}
                          onClick={() => { setLang(l.value); setScreen("home"); }}>
                          {l.label}
                        </Button>
                      ))}
                    </div>
                  )}
                  <Button size="sm" variant="secondary" onClick={() => setScreen("home")}>{copy.back}</Button>
                </div>
              )}
            </div>
            <p className="mt-3 text-center text-xs text-muted">{copy.smsNote}</p>
          </div>
        </PhoneFrame>

        <Panel title="Why USSD matters for equity">
          <div className="flex flex-col gap-3 p-4 text-sm text-muted">
            <p>
              <b className="text-ink">Zero data-plan requirement:</b> USSD runs over the GSM signalling channel on basic
              feature phones even when a household has zero mobile data balance or no smartphone.
            </p>
            <p>
              <b className="text-ink">Instant consent control:</b> Option 5 gives households the exact same opt-out power
              as the physical push-button on the inverter relay node and the SMS <code className="text-xs">STOP</code> keyword.
            </p>
            <p>
              <b className="text-ink">Next links:</b>{" "}
              <Link to="/household/status" className="text-accent hover:underline">Household status page</Link> ·{" "}
              <Link to="/operator" className="text-accent hover:underline">Local operator app</Link>
            </p>
          </div>
        </Panel>
      </div>
    </div>
  );
}
