import { clock12, clockRange, Lang } from "../i18n";
import { tripText } from "./appliances";

export type MsgKey = "dayahead" | "start" | "end" | "trip" | "monthly" | "stop" | "help";
export type Msgs = Record<MsgKey, { chat: string; sms: string }>;

export interface MsgInput {
  /** Window start / end, "HH:MM" (end may be "24:00"). */
  s: string; e: string;
  /** Date label in the message language. */
  d: string;
  mins: number;
  /** Formatted amount, or null when the amount is not known (never shown as "₹—"). */
  money: string | null;
  inverter: boolean;
  bandW: number;
  /** The appliance(s) to switch off after a trip, in the message language. */
  offItem?: string;
}

/** "शाम 7:30–7:45" / "सायं. 7–रात्री 10" / "7-10 pm": compact 12-hour range for SMS, period word said once. */
export const smsRange = (s: string, e: string, lang: Lang) => clockRange(s, e, lang, true);

/**
 * Household messages. Hindi uses "बिजली कटौती", Marathi "भारनियमन": the words people use for these cuts.
 * Hindi/Marathi SMS start with "सांझ:", use 12-hour local times and stay within one Unicode SMS (70
 * characters), except the day-ahead notice to homes without an inverter, which also has to warn that STOP
 * means full cuts (the UI shows its part count). Every day-ahead SMS carries STOP.
 */
export function messages(lang: Lang, m: MsgInput): Msgs {
  const { s, e, d, mins, money, inverter, bandW } = m;
  if (lang === "hi") {
    const r = smsRange(s, e, "hi"), long = clockRange(s, e, "hi");
    const off = m.offItem ?? (bandW >= 750 ? "मिक्सी" : "कूलर");
    return {
      dayahead: inverter
        ? { chat: `कल ${d} को ${long} बिजली कटौती हो सकती है। आपके घर में बिजली रहेगी, पर सिर्फ़ 500 वाट तक: 2 पंखे, 3 LED बल्ब, फ्रिज और फोन चार्जिंग चलेंगे। कूलर, प्रेस या मिक्सी चलाने से मीटर बंद हो सकता है। यह सेवा न चाहें तो STOP भेजें।`,
          sms: `सांझ: कल ${r} कटौती, 500W तक बिजली। न चाहें तो STOP` }
        : { chat: `कल ${d} को ${long} बिजली कटौती हो सकती है। आपके घर में बिजली रहेगी, पर सिर्फ़ 500 वाट तक: 2 पंखे, 3 LED बल्ब, फ्रिज और फोन चार्जिंग चलेंगे। ध्यान दें: आपके घर में इन्वर्टर नहीं है। STOP भेजने पर आप ज़रूरी-बिजली सीमा से बाहर होंगे और कटौती में बारी आने पर बिजली पूरी कट सकती है।`,
          sms: `सांझ: कल ${r} कटौती, बिजली 500W तक। STOP भेजा तो बिजली पूरी कट सकती है` },
      start: { chat: `अभी ${long} बिजली कटौती है। सिर्फ़ ज़रूरी उपकरण चलाएँ। आपके घर की बिजली बंद नहीं होगी।`, sms: `सांझ: ${r} कटौती। बिजली रहेगी, बस ज़रूरी उपकरण।` },
      end: { chat: `बिजली कटौती ख़त्म हुई। अब सभी उपकरण चला सकते हैं।`, sms: `सांझ: कटौती ख़त्म। सभी उपकरण चला सकते हैं।` },
      trip: { chat: tripText("hi", off, bandW), sms: `सांझ: ${bandW}W से अधिक, मीटर बंद। ${off} बंद करें। 5 मिनट में बिजली आएगी` },
      monthly: inverter
        ? { chat: `इस महीने कटौती के समय आपके घर में ${mins} मिनट ज़रूरी बिजली रही।${money ? ` इन्वर्टर की मदद के लिए आपको ${money} का क्रेडिट मिला।` : ""}`, sms: `सांझ: इस माह ${mins} मिनट ज़रूरी बिजली।${money ? ` इन्वर्टर क्रेडिट ${money}।` : ""}` }
        : { chat: `इस महीने कटौती के समय आपका घर ${mins} मिनट ज़रूरी-बिजली सीमा पर रहा। ${money ? `इसकी भरपाई: ${money}।` : "भरपाई की रकम बिजली विभाग की मंज़ूरी के बाद बताई जाएगी।"}`,
          sms: money ? `सांझ: इस माह ${mins} मिनट सीमित बिजली। भरपाई ${money}।` : `सांझ: इस माह ${mins} मिनट सीमित बिजली। भरपाई मंज़ूरी के बाद।` },
      stop: inverter
        ? { chat: `आपने STOP भेजा। अगली कटौती से आपका इन्वर्टर इस्तेमाल नहीं होगा। ज़रूरी-बिजली सीमा सब घरों पर लागू रहती है। फिर जुड़ने के लिए START या शुरू भेजें।`, sms: `सांझ: STOP मिला। अब इन्वर्टर नहीं लिया जाएगा। फिर जुड़ें: START/शुरू` }
        : { chat: `आपने STOP भेजा। अब आपका घर ज़रूरी-बिजली सीमा में नहीं रहेगा, इसलिए कटौती में बारी आने पर बिजली पूरी कट सकती है। 750 वाट सीमा चाहिए तो B750 भेजें। वापस आने के लिए START या शुरू भेजें।`, sms: `सांझ: STOP मिला। कटौती में बिजली पूरी कट सकती है। वापस: START/शुरू` },
      help: { chat: `मदद के लिए अपनी बिजली सखी को फोन करें या शिकायत (COMPLAINT) लिखकर भेजें। हिंदी शब्द भी चलते हैं: रोकें (STOP), शुरू (START), शिकायत (COMPLAINT)।`,
        sms: `सांझ मदद: बिजली सखी को फोन करें या शिकायत (COMPLAINT) भेजें` },
    };
  }
  if (lang === "mr") {
    const r = smsRange(s, e, "mr"), long = clockRange(s, e, "mr");
    const off = m.offItem ?? (bandW >= 750 ? "मिक्सर" : "कूलर");
    return {
      dayahead: inverter
        ? { chat: `उद्या ${d} रोजी ${long} भारनियमन होऊ शकते. तुमच्या घरी वीज राहील, पण फक्त 500 वॅटपर्यंत: 2 पंखे, 3 LED दिवे, फ्रिज आणि फोन चार्जिंग चालतील. कूलर, इस्त्री किंवा मिक्सर लावल्यास मीटर बंद होऊ शकतो. ही सेवा नको असल्यास STOP पाठवा.`,
          sms: `सांझ: उद्या ${r} भारनियमन; वीज 500W. नको तर STOP` }
        : { chat: `उद्या ${d} रोजी ${long} भारनियमन होऊ शकते. तुमच्या घरी वीज राहील, पण फक्त 500 वॅटपर्यंत. लक्षात ठेवा: तुमच्या घरी इन्व्हर्टर नाही. STOP पाठवल्यास तुम्ही आवश्यक-वीज मर्यादेतून बाहेर पडाल आणि पाळी आल्यावर वीज पूर्ण बंद होऊ शकते.`,
          sms: `सांझ: उद्या ${r} भारनियमन, वीज 500W. STOP केल्यास वीज पूर्ण बंद होऊ शकते` },
      start: { chat: `आता ${long} भारनियमन आहे. फक्त आवश्यक उपकरणे वापरा. तुमची वीज बंद होणार नाही.`, sms: `सांझ: ${r} भारनियमन. वीज राहील; फक्त आवश्यक उपकरणे` },
      end: { chat: `भारनियमन संपले. आता सर्व उपकरणे वापरू शकता.`, sms: `सांझ: भारनियमन संपले. सर्व उपकरणे वापरू शकता.` },
      trip: { chat: tripText("mr", off, bandW), sms: `सांझ: ${bandW}W पेक्षा जास्त, मीटर बंद. ${off} बंद करा. 5 मिनिटांत वीज येईल` },
      monthly: inverter
        ? { chat: `या महिन्यात भारनियमनाच्या वेळी तुमच्या घरी ${mins} मिनिटे आवश्यक वीज होती.${money ? ` इन्व्हर्टरच्या मदतीसाठी तुम्हाला ${money} क्रेडिट मिळाले.` : ""}`, sms: `सांझ: या महिन्यात ${mins} मिनिटे आवश्यक वीज.${money ? ` इन्व्हर्टर क्रेडिट ${money}.` : ""}` }
        : { chat: `या महिन्यात भारनियमनाच्या वेळी तुमचे घर ${mins} मिनिटे आवश्यक-वीज मर्यादेवर होते. ${money ? `याची भरपाई: ${money}.` : "भरपाईची रक्कम महावितरणच्या मंजुरीनंतर कळवली जाईल."}`,
          sms: money ? `सांझ: या महिन्यात ${mins} मिनिटे मर्यादित वीज. भरपाई ${money}.` : `सांझ: या महिन्यात ${mins} मिनिटे मर्यादित वीज. भरपाई मंजुरीनंतर.` },
      stop: inverter
        ? { chat: `तुम्ही STOP पाठवले. पुढच्या भारनियमनापासून तुमचा इन्व्हर्टर वापरला जाणार नाही. आवश्यक-वीज मर्यादा सर्व घरांना लागू राहते. पुन्हा सामील होण्यासाठी START किंवा सुरू पाठवा.`, sms: `सांझ: STOP मिळाले. आता इन्व्हर्टर वापरणार नाही. पुन्हा: START/सुरू` }
        : { chat: `तुम्ही STOP पाठवले. आता तुमचे घर आवश्यक-वीज मर्यादेत राहणार नाही, त्यामुळे भारनियमनात पाळी आल्यावर वीज पूर्ण बंद होऊ शकते. 750 वॅट मर्यादा हवी असल्यास B750 पाठवा. परत येण्यासाठी START किंवा सुरू पाठवा.`, sms: `सांझ: STOP मिळाले. भारनियमनात वीज पूर्ण बंद होऊ शकते. परत: START/सुरू` },
      help: { chat: `मदतीसाठी तुमच्या सांझ दीदीला फोन करा किंवा तक्रार (COMPLAINT) लिहून पाठवा. मराठी शब्दही चालतात: थांबवा (STOP), सुरू (START), तक्रार (COMPLAINT).`,
        sms: `सांझ मदत: सांझ दीदीला फोन करा किंवा तक्रार (COMPLAINT) पाठवा.` },
    };
  }
  const r = smsRange(s, e, "en");
  const off = m.offItem ?? (bandW >= 750 ? "mixer" : "cooler");
  // "₹" is not in the GSM-7 alphabet: one ₹ would make the English SMS Unicode (70 characters).
  const gsm = (x: string) => x.replace(/₹\s?/g, "Rs ");
  return {
    dayahead: inverter
      ? { chat: `Tomorrow, ${d}, there may be load-shedding from ${clockRange(s, e, "en")}. Your home stays on, up to 500 W: 2 fans, 3 LED bulbs, fridge and phone charging will work. A cooler, iron or mixer may trip the meter. Reply STOP if you don't want this service.`,
        sms: `SAANJH: Tomorrow ${r} power limited to 500W. Fans, lights, fridge, phone OK. Avoid cooler/iron. Reply STOP to opt out` }
      : { chat: `Tomorrow, ${d}, there may be load-shedding from ${clockRange(s, e, "en")}. Your home stays on, up to 500 W. Note: your home has no inverter, so if you send STOP you leave the essential band and your power may be fully cut when your turn comes.`,
        sms: `SAANJH: Tomorrow ${r} power limited to 500W. Fans, lights, fridge, phone OK. No inverter: STOP means full cuts in load-shedding` },
    start: { chat: `From now until ${clock12(e, "en")}, essentials only. Your power will stay on.`, sms: `SAANJH: ${r} essentials only. Your power stays on.` },
    end: { chat: `The load-shedding has ended. You can use all your appliances again.`, sms: `SAANJH: Load-shedding over. You can use all appliances again.` },
    trip: { chat: tripText("en", off, bandW), sms: `SAANJH: Meter tripped, use went over ${bandW}W. Turn off the ${off.toLowerCase()}. Power back in 5 min.` },
    monthly: inverter
      ? { chat: `This month your home kept essential power for ${mins} minutes during load-shedding.${money ? ` You earned ${money} in credits for lending your inverter.` : ""}`, sms: `SAANJH: This month ${mins} min of essential power kept on.${money ? ` Inverter credits: ${gsm(money)}.` : ""}` }
      : { chat: `This month your home was on the essential band for ${mins} minutes during load-shedding. ${money ? `Compensation: ${money}.` : "The compensation amount follows once the DISCOM approves it."}`,
        sms: money ? `SAANJH: This month ${mins} min on the essential band. Compensation: ${gsm(money)}.` : `SAANJH: This month ${mins} min on the essential band. Compensation after DISCOM approval.` },
    stop: inverter
      ? { chat: `You sent STOP. From the next load-shedding your inverter will not be used. The essential band still applies to every home. Send START to join again.`, sms: `SAANJH: STOP received. Your inverter won't be used from the next event. Reply START to rejoin.` }
      : { chat: `You sent STOP. Your home is now out of the essential band, so during load-shedding it may be fully disconnected when its turn comes. Reply B750 for the 750 W band. Send START to come back.`, sms: `SAANJH: STOP received. You may be fully cut during load-shedding. Reply START to rejoin.` },
    help: { chat: `For help, call your local operator (Bijli Sakhi) or reply COMPLAINT with your problem.`, sms: `SAANJH help: call your Bijli Sakhi or reply COMPLAINT.` },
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
