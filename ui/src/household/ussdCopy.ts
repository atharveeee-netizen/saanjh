import type { Lang } from "../i18n";
import { bandListText } from "./appliances";

export type Choice = "stop" | "start" | "b500" | "b750" | "out";
export type HomeType = "inv" | "noinv";
export type NoInvBand = 500 | 750 | "out";

export interface UssdState {
  home: HomeType; invOptedOut: boolean; noinvBand: NoInvBand;
  start: string; end: string; dateLabel: string; hasEvent: boolean; bandW: number;
}

export interface UssdCopy {
  items: [string, string][];
  supply: string; shortfall: string; band: string;
  problemPrompt: string; reasons: string[]; problemConfirm: (reason: string) => string; problemDone: string;
  optMenu: string; optItems: [Choice, string][];
  before: Record<Choice, string>; after: Record<Choice, string>;
  confirm: string; back: string; mainMenu: string; langTitle: string; timeout: string;
}

/** USSD text. Screens stay short: a feature phone shows Unicode USSD text in much less space than English. */
export function ussdCopy(lang: Lang, st: UssdState): UssdCopy {
  const { home, invOptedOut, noinvBand, start, end, bandW } = st;
  const effBand = home === "noinv" && noinvBand === 750 ? 750 : bandW;
  if (lang === "hi") {
    return {
      items: [["1", "मेरी बिजली की स्थिति"], ["2", "अगली बिजली कटौती"], ["3", `मेरी ${effBand}W सीमा`], ["4", "शिकायत करें"],
        ["5", home === "inv" ? (invOptedOut ? "इन्वर्टर फिर से दें (START)" : "इन्वर्टर देना बंद करें (STOP)") : "मेरी सीमा का विकल्प"], ["6", "भाषा / Language"]],
      supply: home === "inv"
        ? `आपके घर में बिजली है। ${invOptedOut ? "आपका इन्वर्टर इस्तेमाल नहीं हो रहा।" : "आपकी इन्वर्टर बैटरी 70% से ऊपर रखी जाती है।"}`
        : noinvBand === "out" ? "आपके घर में बिजली है। आप ज़रूरी-बिजली सीमा से बाहर हैं: कटौती में बिजली पूरी कट सकती है।"
        : `आपके घर में बिजली है। कटौती में ${effBand}W तक बिजली मिलेगी।`,
      shortfall: st.hasEvent ? `${start}-${end} बिजली कटौती। ${effBand}W तक बिजली रहेगी।` : "अभी कोई कटौती तय नहीं है।",
      band: bandListText("hi", effBand),
      problemPrompt: "शिकायत का कारण चुनें:", reasons: ["बिजली नहीं है", "मीटर बार-बार बंद होता है", "गलत संदेश मिला", "कुछ और"],
      problemConfirm: (r) => `शिकायत दर्ज करें? कारण: ${r}`, problemDone: "शिकायत दर्ज हुई (#TKT-104)। स्थानीय ऑपरेटर 24 घंटे में फोन करेगा।",
      optMenu: "आपके घर में इन्वर्टर नहीं है। विकल्प चुनें:",
      optItems: [["b500", "500W सीमा पर रहें"], ["b750", "750W सीमा चुनें"], ["out", "सीमा से बाहर हों"]],
      before: {
        stop: "STOP करने पर: अगली कटौती से आपका इन्वर्टर इस्तेमाल नहीं होगा और क्रेडिट नहीं मिलेगा। 500W सीमा फिर भी लागू रहेगी।",
        start: "फिर जुड़ने पर: अगली कटौती से इन्वर्टर की थोड़ी मदद ली जाएगी (70% से नीचे नहीं) और क्रेडिट मिलेगा।",
        b500: "500W सीमा: 2 पंखे, 3 बल्ब, फ्रिज और फोन चलेंगे।",
        b750: "750W सीमा: कूलर भी चल सकेगा। गहरी कटौती में सीमा 500W हो सकती है।",
        out: "बाहर होने पर: कटौती में आपके घर की बिजली पूरी कट सकती है (बारी-बारी से)।",
      },
      after: {
        stop: "STOP दर्ज हुआ। अगली कटौती से इन्वर्टर इस्तेमाल नहीं होगा। फिर जुड़ने के लिए START भेजें।",
        start: "आप फिर से जुड़ गए।", b500: "आप 500W सीमा पर हैं।", b750: "अगली कटौती से आपकी सीमा 750W है।",
        out: "आप सीमा से बाहर हैं। कटौती में बिजली पूरी कट सकती है। वापस आने के लिए START भेजें।",
      },
      confirm: "1 पक्का करें", back: "0 वापस", mainMenu: "0 मुख्य मेनू", langTitle: "भाषा चुनें", timeout: "सत्र ख़त्म (180 सेकंड)। फिर से डायल करें।",
    };
  }
  if (lang === "mr") {
    return {
      items: [["1", "माझी वीज स्थिती"], ["2", "पुढील भारनियमन"], ["3", `माझी ${effBand}W मर्यादा`], ["4", "तक्रार करा"],
        ["5", home === "inv" ? (invOptedOut ? "इन्व्हर्टर पुन्हा द्या (START)" : "इन्व्हर्टर देणे थांबवा (STOP)") : "माझ्या मर्यादेचा पर्याय"], ["6", "भाषा / Language"]],
      supply: home === "inv"
        ? `तुमच्या घरी वीज आहे. ${invOptedOut ? "तुमचा इन्व्हर्टर वापरला जात नाही." : "तुमची इन्व्हर्टर बॅटरी 70% च्या वर ठेवली जाते."}`
        : noinvBand === "out" ? "तुमच्या घरी वीज आहे. तुम्ही आवश्यक-वीज मर्यादेतून बाहेर आहात: भारनियमनात वीज पूर्ण बंद होऊ शकते."
        : `तुमच्या घरी वीज आहे. भारनियमनात ${effBand}W पर्यंत वीज मिळेल.`,
      shortfall: st.hasEvent ? `${start}-${end} भारनियमन. ${effBand}W पर्यंत वीज राहील.` : "सध्या भारनियमन ठरलेले नाही.",
      band: bandListText("mr", effBand),
      problemPrompt: "तक्रारीचे कारण निवडा:", reasons: ["वीज नाही", "मीटर वारंवार बंद होतो", "चुकीचा संदेश आला", "इतर"],
      problemConfirm: (r) => `तक्रार नोंदवायची? कारण: ${r}`, problemDone: "तक्रार नोंदवली (#TKT-104). स्थानिक ऑपरेटर 24 तासांत फोन करेल.",
      optMenu: "तुमच्या घरी इन्व्हर्टर नाही. पर्याय निवडा:",
      optItems: [["b500", "500W मर्यादेवर राहा"], ["b750", "750W मर्यादा निवडा"], ["out", "मर्यादेतून बाहेर पडा"]],
      before: {
        stop: "STOP केल्यास: पुढच्या भारनियमनापासून तुमचा इन्व्हर्टर वापरला जाणार नाही आणि क्रेडिट मिळणार नाही. 500W मर्यादा तरीही लागू राहील.",
        start: "पुन्हा सामील झाल्यास: पुढच्या भारनियमनात इन्व्हर्टरची थोडी मदत घेतली जाईल (70% च्या खाली नाही) आणि क्रेडिट मिळेल.",
        b500: "500W मर्यादा: 2 पंखे, 3 दिवे, फ्रिज आणि फोन चालतील.",
        b750: "750W मर्यादा: कूलरही चालेल. मोठ्या भारनियमनात मर्यादा 500W होऊ शकते.",
        out: "बाहेर पडल्यास: भारनियमनात तुमच्या घरची वीज पूर्ण बंद होऊ शकते (पाळीपाळीने).",
      },
      after: {
        stop: "STOP नोंदवले. पुढच्या भारनियमनापासून इन्व्हर्टर वापरला जाणार नाही. पुन्हा सामील होण्यासाठी START पाठवा.",
        start: "तुम्ही पुन्हा सामील झालात.", b500: "तुम्ही 500W मर्यादेवर आहात.", b750: "पुढच्या भारनियमनापासून तुमची मर्यादा 750W आहे.",
        out: "तुम्ही मर्यादेतून बाहेर आहात. भारनियमनात वीज पूर्ण बंद होऊ शकते. परत येण्यासाठी START पाठवा.",
      },
      confirm: "1 नक्की करा", back: "0 मागे", mainMenu: "0 मुख्य मेनू", langTitle: "भाषा निवडा", timeout: "सत्र संपले (180 सेकंद). पुन्हा डायल करा.",
    };
  }
  return {
    items: [["1", "My supply"], ["2", "Next load-shedding"], ["3", `My band (${effBand} W)`], ["4", "Report a problem"],
      ["5", home === "inv" ? (invOptedOut ? "Lend inverter again (START)" : "Stop lending inverter (STOP)") : "My band choice"], ["6", "Language"]],
    supply: home === "inv"
      ? `Your home has power. ${invOptedOut ? "Your inverter is not being used." : "Your inverter battery is kept above 70%."}`
      : noinvBand === "out" ? "Your home has power. You are out of the essential band: during load-shedding your power may be fully cut."
      : `Your home has power. During load-shedding you get up to ${effBand} W.`,
    shortfall: st.hasEvent ? `${start}-${end} load-shedding. Up to ${effBand} W stays on.` : "No load-shedding scheduled now.",
    band: bandListText("en", effBand),
    problemPrompt: "Choose the reason:", reasons: ["No power", "Meter keeps tripping", "Wrong message", "Something else"],
    problemConfirm: (r) => `File a complaint? Reason: ${r}`, problemDone: "Complaint filed (#TKT-104). Your local operator calls back within 24 h.",
    optMenu: "Your home has no inverter. Choose:",
    optItems: [["b500", "Stay on the 500 W band"], ["b750", "Choose the 750 W band"], ["out", "Opt out of the band"]],
    before: {
      stop: "If you STOP: from the next load-shedding your inverter is not used and you earn no credits. The 500 W band still applies.",
      start: "If you rejoin: from the next load-shedding a little of your inverter battery is used (never below 70%) and you earn credits.",
      b500: "500 W band: 2 fans, 3 bulbs, fridge and phone work.",
      b750: "750 W band: a cooler also fits. In a deep load-shedding it may drop to 500 W.",
      out: "If you opt out: during load-shedding your home may be fully disconnected instead (homes take turns).",
    },
    after: {
      stop: "STOP recorded. Your inverter will not be used from the next load-shedding. Send START to rejoin.",
      start: "You have joined again.", b500: "You are on the 500 W band.", b750: "Your band is 750 W from the next load-shedding.",
      out: "You are out of the essential band. During load-shedding your power may be fully cut. Send START to come back.",
    },
    confirm: "1 Confirm", back: "0 Back", mainMenu: "0 Main menu", langTitle: "Choose language", timeout: "Session ended (180 s). Please dial again.",
  };
}
