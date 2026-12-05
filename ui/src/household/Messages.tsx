import { useState } from "react";
import { Link } from "react-router-dom";
import { pickEvent } from "../data/api";
import { useEvents, useMeta } from "../data/hooks";
import { eventEndLabel } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { Panel, StatusBadge } from "../design/data";
import { cx, SegmentedControl } from "../design/primitives";
import { fmtDateLang, Lang, LANGS, REVIEW_NOTE, rupees } from "../i18n";
import { LangSwitch, PhoneFrame } from "../pages/PhoneFrame";
import { BAND_W, tripText } from "./appliances";
import { USSD_CODE, USSD_CODE_NOTE } from "./ussdCode";

type Key = "dayahead" | "start" | "end" | "trip" | "monthly" | "stop" | "help";
type Msgs = Record<Key, { chat: string; sms: string }>;

/**
 * Household messages. Hindi uses "बिजली कटौती", Marathi "भारनियमन": the words people use for these cuts.
 * Day-ahead SMS carry the STOP opt-out in every language and stay within one Unicode segment (70 characters).
 */
function messages(lang: Lang, s: string, e: string, d: string, mins: number, money: string, inverter: boolean, bandW: number): Msgs {
  if (lang === "hi") return {
    dayahead: { chat: `कल ${d} को ${s} से ${e} तक बिजली कटौती हो सकती है। आपके घर में बिजली रहेगी, पर सिर्फ़ 500 वाट तक: 2 पंखे, 3 LED बल्ब, फ्रिज और फोन चार्जिंग चलेंगे। कूलर, प्रेस या मिक्सी चलाने से मीटर बंद हो सकता है। यह सेवा न चाहें तो STOP भेजें।`,
      sms: `SAANJH: कल ${s}-${e} कटौती, बिजली 500W तक। न चाहें तो STOP भेजें` },
    start: { chat: `अभी ${s} से ${e} तक बिजली कटौती है। सिर्फ़ ज़रूरी उपकरण चलाएँ। आपके घर की बिजली बंद नहीं होगी।`, sms: `SAANJH: ${s}-${e} कटौती। सिर्फ़ ज़रूरी उपकरण चलाएँ, बिजली रहेगी।` },
    end: { chat: `बिजली कटौती ख़त्म हुई। अब सभी उपकरण चला सकते हैं।`, sms: `SAANJH: कटौती ख़त्म। सभी उपकरण चला सकते हैं।` },
    trip: { chat: tripText("hi", "कूलर", bandW), sms: `SAANJH: ${bandW}W से ज़्यादा चलने से मीटर बंद। कूलर बंद करें। 5 मिनट में बिजली लौटेगी।` },
    monthly: inverter
      ? { chat: `इस महीने कटौती के समय आपके घर में ${mins} मिनट ज़रूरी बिजली रही। इन्वर्टर की मदद के लिए आपको ${money} का क्रेडिट मिला।`, sms: `SAANJH: इस माह ${mins} मिनट ज़रूरी बिजली। इन्वर्टर क्रेडिट ${money}।` }
      : { chat: `इस महीने कटौती के समय आपका घर ${mins} मिनट ज़रूरी-बिजली सीमा पर रहा। इसकी भरपाई: ${money}।`, sms: `SAANJH: इस माह ${mins} मिनट सीमित बिजली। भरपाई ${money}।` },
    stop: inverter
      ? { chat: `आपने STOP भेजा। अगली कटौती से आपका इन्वर्टर इस्तेमाल नहीं होगा। ज़रूरी-बिजली सीमा सब घरों पर लागू रहती है। फिर जुड़ने के लिए START भेजें।`, sms: `SAANJH: STOP मिला। अगली बार से इन्वर्टर नहीं लिया जाएगा। फिर जुड़ें: START` }
      : { chat: `आपने STOP भेजा। अब आपका घर ज़रूरी-बिजली सीमा में नहीं रहेगा, इसलिए कटौती में बिजली पूरी कट सकती है। 750 वाट सीमा चाहिए तो B750 भेजें। वापस आने के लिए START भेजें।`, sms: `SAANJH: STOP मिला। कटौती में बिजली पूरी कट सकती है। वापस: START` },
    help: { chat: `मदद के लिए अपने स्थानीय ऑपरेटर को फोन करें या COMPLAINT लिखकर भेजें।`, sms: `SAANJH मदद: स्थानीय ऑपरेटर को फोन करें या COMPLAINT भेजें।` },
  };
  if (lang === "mr") return {
    dayahead: { chat: `उद्या ${d} रोजी ${s} ते ${e} भारनियमन होऊ शकते. तुमच्या घरी वीज राहील, पण फक्त 500 वॅटपर्यंत: 2 पंखे, 3 LED दिवे, फ्रिज आणि फोन चार्जिंग चालतील. कूलर, इस्त्री किंवा मिक्सर लावल्यास मीटर बंद होऊ शकतो. ही सेवा नको असल्यास STOP पाठवा.`,
      sms: `SAANJH: उद्या ${s}-${e} भारनियमनात वीज 500W. नको असल्यास STOP पाठवा` },
    start: { chat: `आता ${s} ते ${e} भारनियमन आहे. फक्त आवश्यक उपकरणे वापरा. तुमची वीज बंद होणार नाही.`, sms: `SAANJH: ${s}-${e} भारनियमन. फक्त आवश्यक उपकरणे वापरा, वीज राहील.` },
    end: { chat: `भारनियमन संपले. आता सर्व उपकरणे वापरू शकता.`, sms: `SAANJH: भारनियमन संपले. सर्व उपकरणे वापरू शकता.` },
    trip: { chat: tripText("mr", "कूलर", bandW), sms: `SAANJH: ${bandW}W पेक्षा जास्त वापरामुळे मीटर बंद. कूलर बंद करा. 5 मिनिटांत वीज येईल.` },
    monthly: inverter
      ? { chat: `या महिन्यात भारनियमनाच्या वेळी तुमच्या घरी ${mins} मिनिटे आवश्यक वीज होती. इन्व्हर्टरच्या मदतीसाठी तुम्हाला ${money} क्रेडिट मिळाले.`, sms: `SAANJH: या महिन्यात ${mins} मिनिटे आवश्यक वीज. इन्व्हर्टर क्रेडिट ${money}.` }
      : { chat: `या महिन्यात भारनियमनाच्या वेळी तुमचे घर ${mins} मिनिटे आवश्यक-वीज मर्यादेवर होते. याची भरपाई: ${money}.`, sms: `SAANJH: या महिन्यात ${mins} मिनिटे मर्यादित वीज. भरपाई ${money}.` },
    stop: inverter
      ? { chat: `तुम्ही STOP पाठवले. पुढच्या भारनियमनापासून तुमचा इन्व्हर्टर वापरला जाणार नाही. आवश्यक-वीज मर्यादा सर्व घरांना लागू राहते. पुन्हा सामील होण्यासाठी START पाठवा.`, sms: `SAANJH: STOP मिळाले. पुढील वेळेपासून इन्व्हर्टर वापरणार नाही. पुन्हा: START` }
      : { chat: `तुम्ही STOP पाठवले. आता तुमचे घर आवश्यक-वीज मर्यादेत राहणार नाही, त्यामुळे भारनियमनात वीज पूर्ण बंद होऊ शकते. 750 वॅट मर्यादा हवी असल्यास B750 पाठवा. परत येण्यासाठी START पाठवा.`, sms: `SAANJH: STOP मिळाले. भारनियमनात वीज पूर्ण बंद होऊ शकते. परत: START` },
    help: { chat: `मदतीसाठी तुमच्या स्थानिक ऑपरेटरला फोन करा किंवा COMPLAINT लिहून पाठवा.`, sms: `SAANJH मदत: स्थानिक ऑपरेटरला फोन करा किंवा COMPLAINT पाठवा.` },
  };
  return {
    dayahead: { chat: `Tomorrow, ${d}, there may be load-shedding from ${s} to ${e}. Your home stays on, up to 500 W: 2 fans, 3 LED bulbs, fridge and phone charging will work. A cooler, iron or mixer may trip the meter. Reply STOP if you don't want this service.`,
      sms: `SAANJH: Tomorrow ${s}-${e} power limited to 500W. Fans, lights, fridge, phone OK. Avoid cooler/iron. Reply STOP to opt out` },
    start: { chat: `From now until ${e}, essentials only. Your power will stay on.`, sms: `SAANJH: ${s}-${e} essentials only. Your power stays on.` },
    end: { chat: `The load-shedding has ended. You can use all your appliances again.`, sms: `SAANJH: Load-shedding over. You can use all appliances again.` },
    trip: { chat: tripText("en", "Cooler", bandW), sms: `SAANJH: Meter tripped, use went over ${bandW}W. Turn off the cooler. Power back in 5 min.` },
    monthly: inverter
      ? { chat: `This month your home kept essential power for ${mins} minutes during load-shedding. You earned ${money} in credits for lending your inverter.`, sms: `SAANJH: This month ${mins} min of essential power kept on. Inverter credits: ${money}.` }
      : { chat: `This month your home was on the essential band for ${mins} minutes during load-shedding. Compensation: ${money}.`, sms: `SAANJH: This month ${mins} min on the essential band. Compensation: ${money}.` },
    stop: inverter
      ? { chat: `You sent STOP. From the next load-shedding your inverter will not be used. The essential band still applies to every home. Send START to join again.`, sms: `SAANJH: STOP received. Your inverter won't be used from the next event. Reply START to rejoin.` }
      : { chat: `You sent STOP. Your home is now out of the essential band, so during load-shedding it may be fully disconnected instead. Reply B750 for the 750 W band. Send START to come back.`, sms: `SAANJH: STOP received. You may be fully cut during load-shedding. Reply START to rejoin.` },
    help: { chat: `For help, call your local operator or reply COMPLAINT with your problem.`, sms: `SAANJH help: call your local operator or reply COMPLAINT.` },
  };
}

const GSM = /^[A-Za-z0-9 @£$¥èéùìòÇØøÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ!"#¤%&'()*+,\-./:;<=>?¡ÄÖÑÜ§¿äöñüà\n\r]*$/;
/** GSM-7: 160 per SMS (153 when split). Hindi/Marathi are UCS-2: 70 per SMS (67 when split). */
export function smsInfo(text: string) {
  const unicode = !GSM.test(text);
  const len = [...text].length;
  const single = unicode ? 70 : 160, multi = unicode ? 67 : 153;
  const parts = len <= single ? 1 : Math.ceil(len / multi);
  return { unicode, len, single, parts };
}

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
  const [home, setHome] = useState<"inv" | "noinv">("inv");
  const evQ = useEvents();
  const meta = useMeta();
  const ev = pickEvent(evQ.data ?? [], day?.date);
  const s = ev?.start ?? "18:30", e = ev ? eventEndLabel(ev) : "20:30";
  const d = day ? fmtDateLang(day.date, lang) : "–";
  const inverter = home === "inv";
  // Inverter owners: the example monthly credit. Capped homes: compensation per WS-B economics; amount unknown → "₹—".
  const capped = meta.data?.household_compensation_month_rs as number | undefined;
  const money = inverter ? rupees(64) : rupees(capped);
  const m = messages(lang, s, e, d, 185, money, inverter, BAND_W);
  // The example meter trip happens inside the window (start + 45 min), never before it.
  const tripAt = (() => {
    const m = /^(\d{1,2}):(\d{2})$/.exec(s);
    if (!m) return s;
    const t = (Number(m[1]) * 60 + Number(m[2]) + 45) % (24 * 60);
    return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
  })();
  const flows: [Key, string, string][] = [
    ["dayahead", "Day-ahead notice", "Previous day, 19:00"], ["start", "Start of window", s], ["trip", "Meter trip (if use goes over the band)", tripAt],
    ["end", "End of window", e], ["monthly", inverter ? "Monthly summary with credits (inverter owners)" : "Monthly summary with compensation (capped homes)", "1st of the month"],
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
          <SegmentedControl label="Household type" value={home} onValueChange={(v) => setHome(v as "inv" | "noinv")}
            options={[{ value: "inv", label: "With inverter" }, { value: "noinv", label: "Without inverter" }]} />
          <LangSwitch value={lang} onChange={setLang} options={LANGS} />
        </div>
      </div>
      <p className="text-xs text-muted"><StatusBadge status="warn" label="Translation" /> {REVIEW_NOTE}</p>

      <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
        <PhoneFrame label="Chat messages (rendered mock-up, no app branding)">
          <div className={cx("flex flex-col gap-3 bg-sunken px-3 py-4", deva)} lang={lang} data-testid="chat">
            <p className="text-center text-xs text-muted" lang="en">SAANJH · {dt?.id}</p>
            {flows.map(([k, , time]) => <Bubble key={k} text={m[k].chat} time={time} />)}
            <Bubble out text="STOP" time="21:02" />
            <Bubble text={m.stop.chat} time="21:02" />
            <Bubble out text="HELP" time="21:05" />
            <Bubble text={m.help.chat} time="21:05" />
          </div>
        </PhoneFrame>

        <Panel title="SMS versions" className="xl:col-span-2">
          <p className="px-4 pt-3 text-xs text-muted">Hindi and Marathi SMS are Unicode (UCS-2): 70 characters fit in one SMS, 67 per part when split. English (GSM-7) fits 160. Messages over one SMS are flagged and cost more to send.</p>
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
            <dt className="font-semibold">STOP</dt><dd className="m-0">Opt out, honoured from the next event at the latest. With an inverter: the relay and appliance control are disabled, and the essential band still applies. Without an inverter: the home leaves the essential band and may be fully disconnected (rotated) instead. The reply says so.</dd>
            <dt className="font-semibold">B750</dt><dd className="m-0">Homes without an inverter: ask for the 750 W band. In a deep shortfall the gateway may still lower it to 500 W.</dd>
            <dt className="font-semibold">START</dt><dd className="m-0">Join again.</dd>
            <dt className="font-semibold">HELP</dt><dd className="m-0">Local operator's number and how to complain.</dd>
            <dt className="font-semibold">COMPLAINT</dt><dd className="m-0">Opens a ticket for the local operator (follow-up within 24 hours) and the DISCOM call centre.</dd>
          </dl>
        </Panel>
        <Panel title="Voice call script for feature phones (IVR)">
          <ol className="flex list-decimal flex-col gap-2 py-4 pl-9 pr-4 text-base">
            <li>“Namaste. This is SAANJH for your electricity line {dt?.id}.”</li>
            <li>“Tomorrow between {s} and {e}, power will be limited, not cut. Two fans, three bulbs, the fridge and phone charging will work.”</li>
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
