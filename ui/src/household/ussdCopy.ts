import { clockRange, Lang } from "../i18n";
import type { HomeType, NoInvBand } from "./householdState";

export type { HomeType, NoInvBand } from "./householdState";
export type Choice = "stop" | "start" | "b500" | "b750" | "out";

export interface UssdState {
  home: HomeType; invOptedOut: boolean; noinvBand: NoInvBand;
  start: string; end: string; dateLabel: string; hasEvent: boolean; bandW: number;
}

/**
 * Every screen is a list of pages. A feature phone shows a Unicode (Devanagari) USSD screen in about
 * 80 characters, so Hindi and Marathi screens are split into pages of at most USSD_SCREEN_MAX characters
 * (checked by e2e/unit.spec.ts); "1" goes to the next page. Replies inside USSD point at menu numbers,
 * not SMS keywords.
 */
export const USSD_SCREEN_MAX = 80;

export interface UssdCopy {
  title: string;
  items: [string, string][];
  supply: string[]; shortfall: string[]; band: string[];
  problemPrompt: string; reasons: string[]; problemConfirm: (reason: string) => string; problemDone: string;
  optMenu: string; optItems: [Choice, string][];
  before: Record<Choice, string[]>; after: Record<Choice, string>;
  confirm: string; back: string; next: string; mainMenu: string; langTitle: string; timeout: string;
}

/** Choices the band menu offers a home without an inverter, given where it is now (START when out). */
export function noinvChoices(band: NoInvBand): Choice[] {
  if (band === "out") return ["start"];
  if (band === 750) return ["b500", "out"];
  return ["b750", "out"];
}

export function ussdCopy(lang: Lang, st: UssdState): UssdCopy {
  const { home, invOptedOut, noinvBand, start, end, bandW } = st;
  const out = home === "noinv" && noinvBand === "out";
  const effBand = home === "noinv" && noinvBand === 750 ? 750 : bandW;
  const range = clockRange(start, end, lang);
  if (lang === "hi") {
    const labels: Record<Choice, string> = { stop: "इन्वर्टर बंद (STOP)", start: "फिर जुड़ें (START)", b500: "500W पर लौटें", b750: "750W सीमा लें", out: "सीमा छोड़ें (STOP)" };
    return {
      title: "सांझ",
      items: [["1", "बिजली"], ["2", "अगली कटौती"], ["3", out ? "सीमा: बाहर" : `सीमा ${effBand}W`], ["4", "शिकायत"],
        ["5", home === "inv" ? (invOptedOut ? labels.start : labels.stop) : out ? labels.start : "सीमा बदलें"], ["6", "भाषा"]],
      supply: home === "inv"
        ? ["आपके घर में बिजली है।", invOptedOut ? "आपका इन्वर्टर इस्तेमाल नहीं हो रहा। फिर जुड़ना: मेनू में 5" : "इन्वर्टर बैटरी 70% से ऊपर रखी जाती है।"]
        : out ? ["आपके घर में बिजली है।", "आप सीमा से बाहर हैं: कटौती में बारी आने पर बिजली पूरी कट सकती है।"]
        : [`आपके घर में बिजली है। कटौती में ${effBand}W तक बिजली मिलेगी।`],
      shortfall: !st.hasEvent ? ["अभी कोई कटौती तय नहीं है।"]
        : out ? [`${range} कटौती।`, "आप सीमा से बाहर हैं: बारी आने पर बिजली पूरी कट सकती है।"]
        : [`${range} कटौती। ${effBand}W तक बिजली रहेगी।`],
      band: out ? ["आप ज़रूरी-बिजली सीमा से बाहर हैं। कटौती में बिजली पूरी कट सकती है।", "वापस 500W सीमा पर आने के लिए मेनू में 5 चुनें।"]
        : effBand >= 750 ? [`${effBand}W में: 2 पंखे, 3 बल्ब, फ्रिज, फोन, कूलर, टीवी (≈610W)।`, "मिक्सी या प्रेस चलाने से मीटर बंद (ट्रिप) हो सकता है।"]
        : [`${effBand}W में: 2 पंखे, 3 LED बल्ब, फ्रिज, फोन चार्जिंग (≈350W)।`, "कूलर, प्रेस या मिक्सी चलाने से मीटर बंद (ट्रिप) हो सकता है।"],
      problemPrompt: "शिकायत का कारण:", reasons: ["बिजली नहीं है", "मीटर बार-बार बंद", "गलत संदेश", "कुछ और"],
      problemConfirm: (r) => `शिकायत दर्ज करें? कारण: ${r}`, problemDone: "शिकायत दर्ज हुई (#TKT-104)। बिजली सखी 24 घंटे में फोन करेगी।",
      optMenu: "बिना इन्वर्टर का घर। चुनें:",
      optItems: noinvChoices(noinvBand).map((c) => [c, labels[c]]),
      before: {
        stop: ["STOP करने पर अगली कटौती से इन्वर्टर नहीं लिया जाएगा, क्रेडिट नहीं मिलेगा।", "500W सीमा फिर भी लागू रहेगी।"],
        start: home === "inv" ? ["फिर जुड़ने पर कटौती में इन्वर्टर बैटरी से थोड़ी बिजली ली जाएगी।", "बैटरी 70% से नीचे नहीं जाएगी। इसका क्रेडिट मिलेगा।"]
          : ["फिर जुड़ने पर: अगली कटौती से आपको 500W तक बिजली मिलेगी।"],
        b500: ["500W सीमा: 2 पंखे, 3 बल्ब, फ्रिज और फोन चलेंगे।"],
        b750: ["750W सीमा: कूलर भी चल सकेगा।", "ज़्यादा कटौती में सीमा 500W हो सकती है।"],
        out: ["सीमा छोड़ने पर: कटौती में बारी आने पर आपकी बिजली पूरी कट सकती है।", "इन्वर्टर नहीं है, इसलिए कोई बैकअप नहीं रहेगा।"],
      },
      after: {
        stop: "STOP दर्ज हुआ। अब इन्वर्टर नहीं लिया जाएगा। फिर जुड़ना: मेनू में 5",
        start: "आप फिर से जुड़ गए।", b500: "आप 500W सीमा पर हैं।", b750: "अगली कटौती से आपकी सीमा 750W है।",
        out: "आप सीमा से बाहर हैं। बिजली पूरी कट सकती है। फिर जुड़ना: मेनू में 5",
      },
      confirm: "1 पक्का करें", back: "0 वापस", next: "1 आगे", mainMenu: "0 मुख्य मेनू", langTitle: "भाषा चुनें", timeout: "समय ख़त्म (180 सेकंड)। फिर से डायल करें।",
    };
  }
  if (lang === "mr") {
    const labels: Record<Choice, string> = { stop: "इन्व्हर्टर बंद (STOP)", start: "परत या (START)", b500: "500W वर परत", b750: "750W मर्यादा घ्या", out: "मर्यादा सोडा (STOP)" };
    return {
      title: "सांझ",
      items: [["1", "वीज"], ["2", "भारनियमन"], ["3", out ? "मर्यादा: बाहेर" : `मर्यादा ${effBand}W`], ["4", "तक्रार"],
        ["5", home === "inv" ? (invOptedOut ? labels.start : labels.stop) : out ? labels.start : "मर्यादा बदला"], ["6", "भाषा"]],
      supply: home === "inv"
        ? ["तुमच्या घरी वीज आहे.", invOptedOut ? "तुमचा इन्व्हर्टर वापरला जात नाही. पुन्हा सामील: मेनूत 5" : "इन्व्हर्टर बॅटरी 70% च्या वर ठेवली जाते."]
        : out ? ["तुमच्या घरी वीज आहे.", "तुम्ही मर्यादेतून बाहेर आहात: पाळी आल्यावर वीज पूर्ण बंद होऊ शकते."]
        : [`तुमच्या घरी वीज आहे. भारनियमनात ${effBand}W पर्यंत वीज मिळेल.`],
      shortfall: !st.hasEvent ? ["सध्या भारनियमन ठरलेले नाही."]
        : out ? [`${range} भारनियमन.`, "तुम्ही मर्यादेबाहेर आहात: पाळी आल्यावर वीज पूर्ण बंद होऊ शकते."]
        : [`${range} भारनियमन. ${effBand}W पर्यंत वीज राहील.`],
      band: out ? ["तुम्ही मर्यादेबाहेर आहात. भारनियमनात वीज पूर्ण बंद होऊ शकते.", "500W मर्यादेवर परत येण्यासाठी मेनूत 5 निवडा."]
        : effBand >= 750 ? [`${effBand}W मध्ये: 2 पंखे, 3 दिवे, फ्रिज, फोन, कूलर, टीव्ही (≈610W).`, "मिक्सर किंवा इस्त्री लावल्यास मीटर बंद (ट्रिप) होऊ शकतो."]
        : [`${effBand}W मध्ये: 2 पंखे, 3 LED दिवे, फ्रिज, फोन चार्जिंग (≈350W).`, "कूलर, इस्त्री किंवा मिक्सर लावल्यास मीटर बंद (ट्रिप) होऊ शकतो."],
      problemPrompt: "तक्रारीचे कारण:", reasons: ["वीज नाही", "मीटर वारंवार बंद", "चुकीचा संदेश", "इतर"],
      problemConfirm: (r) => `तक्रार नोंदवायची? कारण: ${r}`, problemDone: "तक्रार नोंदवली (#TKT-104). सांझ दीदी 24 तासांत फोन करेल.",
      optMenu: "इन्व्हर्टर नसलेले घर. निवडा:",
      optItems: noinvChoices(noinvBand).map((c) => [c, labels[c]]),
      before: {
        stop: ["STOP केल्यास पुढील भारनियमनात इन्व्हर्टर वापरणार नाही, क्रेडिट नाही.", "500W मर्यादा तरीही लागू राहील."],
        start: home === "inv" ? ["पुन्हा सामील झाल्यास इन्व्हर्टर बॅटरीतील थोडी वीज घेतली जाईल.", "बॅटरी 70% च्या खाली जाणार नाही. त्याचे क्रेडिट मिळेल."]
          : ["पुन्हा सामील झाल्यास भारनियमनात 500W पर्यंत वीज मिळेल."],
        b500: ["500W मर्यादा: 2 पंखे, 3 दिवे, फ्रिज आणि फोन चालतील."],
        b750: ["750W मर्यादा: कूलरही चालेल.", "जास्त भारनियमनात मर्यादा 500W होऊ शकते."],
        out: ["मर्यादा सोडल्यास: भारनियमनात पाळी आल्यावर तुमची वीज पूर्ण बंद होऊ शकते.", "इन्व्हर्टर नाही, त्यामुळे बॅकअप राहणार नाही."],
      },
      after: {
        stop: "STOP नोंदवले. आता इन्व्हर्टर वापरणार नाही. पुन्हा सामील: मेनूत 5",
        start: "तुम्ही पुन्हा सामील झालात.", b500: "तुम्ही 500W मर्यादेवर आहात.", b750: "पुढच्या भारनियमनापासून तुमची मर्यादा 750W आहे.",
        out: "तुम्ही मर्यादेबाहेर. वीज पूर्ण बंद होऊ शकते. पुन्हा सामील: मेनूत 5",
      },
      confirm: "1 नक्की करा", back: "0 मागे", next: "1 पुढे", mainMenu: "0 मुख्य मेनू", langTitle: "भाषा निवडा", timeout: "वेळ संपली (180 सेकंद). पुन्हा डायल करा.",
    };
  }
  const labels: Record<Choice, string> = { stop: "Stop lending inverter (STOP)", start: "Rejoin (START)", b500: "Back to the 500 W band", b750: "Choose the 750 W band", out: "Leave the band (STOP)" };
  return {
    title: "SAANJH",
    items: [["1", "My supply"], ["2", "Next load-shedding"], ["3", out ? "My band: opted out" : `My band (${effBand} W)`], ["4", "Report a problem"],
      ["5", home === "inv" ? (invOptedOut ? labels.start : labels.stop) : out ? labels.start : "My band choice"], ["6", "Language"]],
    supply: home === "inv"
      ? [`Your home has power. ${invOptedOut ? "Your inverter is not being used. To rejoin, choose 5 in the menu." : "Your inverter battery is kept above 70%."}`]
      : out ? ["Your home has power. You are out of the essential band: during load-shedding your power may be fully cut when your turn comes."]
      : [`Your home has power. During load-shedding you get up to ${effBand} W.`],
    shortfall: !st.hasEvent ? ["No load-shedding scheduled now."]
      : out ? [`Load-shedding ${range}. You are out of the essential band: your power may be fully cut. To rejoin, choose 5 in the menu.`]
      : [`Load-shedding ${range}. Up to ${effBand} W stays on.`],
    band: out ? ["You are out of the essential band: during load-shedding your power may be fully cut. To get the 500 W band back, choose 5 in the menu."]
      : effBand >= 750 ? [`${effBand} W fits: 2 fans + 3 LED bulbs + fridge + phone charging + air cooler + TV ≈ 610 W. A mixer or iron may trip the meter.`]
      : [`${effBand} W fits: 2 fans + 3 LED bulbs + fridge + phone charging ≈ 350 W. A cooler, iron or mixer may trip the meter.`],
    problemPrompt: "Choose the reason:", reasons: ["No power", "Meter keeps tripping", "Wrong message", "Something else"],
    problemConfirm: (r) => `File a complaint? Reason: ${r}`, problemDone: "Complaint filed (#TKT-104). Your local operator calls back within 24 h.",
    optMenu: "Your home has no inverter. Choose:",
    optItems: noinvChoices(noinvBand).map((c) => [c, labels[c]]),
    before: {
      stop: ["If you STOP: from the next load-shedding your inverter is not used and you earn no credits. The 500 W band still applies."],
      start: home === "inv" ? ["If you rejoin: from the next load-shedding a little of your inverter battery is used (never below 70%) and you earn credits."]
        : ["If you rejoin: from the next load-shedding you get up to 500 W again."],
      b500: ["500 W band: 2 fans, 3 bulbs, fridge and phone work."],
      b750: ["750 W band: a cooler also fits. In a bigger load-shedding it may drop to 500 W."],
      out: ["If you leave the band: during load-shedding your home may be fully cut when its turn comes. With no inverter you have no backup."],
    },
    after: {
      stop: "STOP recorded. Your inverter will not be used from the next load-shedding. To rejoin, choose 5 in the menu.",
      start: "You have joined again.", b500: "You are on the 500 W band.", b750: "Your band is 750 W from the next load-shedding.",
      out: "You are out of the essential band. During load-shedding your power may be fully cut. To rejoin, choose 5 in the menu.",
    },
    confirm: "1 Confirm", back: "0 Back", next: "1 Next", mainMenu: "0 Main menu", langTitle: "Choose language", timeout: "Session ended (180 s). Please dial again.",
  };
}

/** The text of a menu screen as the phone shows it (title, then one numbered line per option). */
export function menuText(title: string, items: [string, string][]) {
  return [title, ...items.map(([n, l]) => `${n} ${l}`)].join("\n");
}

/**
 * Every screen text a session can show for this state, page by page, with the key it is shown under.
 * Used by the tests to check the ≤ 80-character rule for Hindi and Marathi.
 */
export function allScreens(lang: Lang, st: UssdState): { id: string; text: string }[] {
  const c = ussdCopy(lang, st);
  const out: { id: string; text: string }[] = [];
  const pages = (id: string, ps: string[], footer: string) => ps.forEach((p, i) => out.push({ id: `${id}#${i + 1}`, text: `${p}\n${i < ps.length - 1 ? c.next : footer}` }));
  out.push({ id: "home", text: menuText(c.title, c.items) });
  pages("supply", c.supply, c.mainMenu);
  pages("shortfall", c.shortfall, c.mainMenu);
  pages("band", c.band, c.mainMenu);
  out.push({ id: "problem", text: `${menuText(c.problemPrompt, c.reasons.map((r, i) => [String(i + 1), r]))}\n${c.back}` });
  c.reasons.forEach((r, i) => out.push({ id: `problem_confirm_${i}`, text: `${c.problemConfirm(r)}\n${c.confirm}\n${c.back}` }));
  out.push({ id: "problem_done", text: `${c.problemDone}\n${c.mainMenu}` });
  out.push({ id: "opt_menu", text: `${menuText(c.optMenu, c.optItems.map(([, l], i) => [String(i + 1), l]))}\n${c.back}` });
  (Object.keys(c.before) as Choice[]).forEach((k) => {
    c.before[k].forEach((p, i) => out.push({ id: `before_${k}#${i + 1}`, text: `${p}\n${i < c.before[k].length - 1 ? c.next : `${c.confirm}\n${c.back}`}` }));
    out.push({ id: `after_${k}`, text: `${c.after[k]}\n${c.mainMenu}` });
  });
  out.push({ id: "timeout", text: c.timeout });
  return out;
}
