import type { Lang } from "../i18n";

/**
 * One 500 W appliance list for the status page, USSD and SMS.
 * 2 fans + 3 LED + fridge + phone = 340 W ≈ 350 W, leaving headroom for a fridge compressor start.
 */
export const BAND_W = 500;

export interface Appliance { key: string; en: string; hi: string; mr: string; w: number; count: number; essential: boolean }
export const APPLIANCES: Appliance[] = [
  { key: "fan", en: "2 ceiling fans", hi: "2 पंखे", mr: "2 पंखे", w: 150, count: 2, essential: true },
  { key: "light", en: "3 LED bulbs", hi: "3 LED बल्ब", mr: "3 LED दिवे", w: 30, count: 3, essential: true },
  { key: "fridge", en: "Fridge", hi: "फ्रिज", mr: "फ्रिज", w: 150, count: 1, essential: true },
  { key: "phone", en: "Phone charging", hi: "फोन चार्जिंग", mr: "फोन चार्जिंग", w: 10, count: 1, essential: true },
  { key: "tv", en: "TV", hi: "टीवी", mr: "टीव्ही", w: 70, count: 1, essential: false },
  { key: "cooler", en: "Air cooler", hi: "कूलर", mr: "कूलर", w: 200, count: 1, essential: false },
  { key: "mixer", en: "Mixer", hi: "मिक्सी", mr: "मिक्सर", w: 500, count: 1, essential: false },
  { key: "iron", en: "Iron", hi: "प्रेस", mr: "इस्त्री", w: 1000, count: 1, essential: false },
];
export const ESSENTIAL_W = APPLIANCES.filter((a) => a.essential).reduce((s, a) => s + a.w, 0); // 340 W

/** The sentence used everywhere for "what fits in the band" (500 W; 750 W adds the cooler and TV). */
export function bandListText(lang: Lang, bandW = BAND_W) {
  if (bandW >= 750) {
    if (lang === "hi") return `${bandW}W में: 2 पंखे + 3 LED बल्ब + फ्रिज + फोन चार्जिंग + कूलर + टीवी ≈ 610W। मिक्सी या प्रेस चलाने से मीटर बंद (ट्रिप) हो सकता है।`;
    if (lang === "mr") return `${bandW}W मध्ये: 2 पंखे + 3 LED दिवे + फ्रिज + फोन चार्जिंग + कूलर + टीव्ही ≈ 610W. मिक्सर किंवा इस्त्री लावल्यास मीटर बंद (ट्रिप) होऊ शकतो.`;
    return `${bandW} W fits: 2 fans + 3 LED bulbs + fridge + phone charging + air cooler + TV ≈ 610 W. A mixer or iron may trip the meter.`;
  }
  if (lang === "hi") return `${bandW}W में: 2 पंखे + 3 LED बल्ब + फ्रिज + फोन चार्जिंग ≈ 350W। कूलर या मिक्सी चलाने से मीटर बंद (ट्रिप) हो सकता है।`;
  if (lang === "mr") return `${bandW}W मध्ये: 2 पंखे + 3 LED दिवे + फ्रिज + फोन चार्जिंग ≈ 350W. कूलर किंवा मिक्सर लावल्यास मीटर बंद (ट्रिप) होऊ शकतो.`;
  return `${bandW} W fits: 2 fans + 3 LED bulbs + fridge + phone charging ≈ 350 W. A cooler or mixer may trip the meter.`;
}

/**
 * What to switch off to get back under the band: the smallest single optional appliance that is enough;
 * otherwise optional appliances biggest first, then essential ones, until the total fits. Empty when it fits.
 */
export function switchOffPlan(on: Record<string, boolean>, bandW = BAND_W): Appliance[] {
  const running = APPLIANCES.filter((a) => on[a.key]);
  let used = running.reduce((s, a) => s + a.w, 0);
  if (used <= bandW) return [];
  const over = used - bandW;
  const optional = running.filter((a) => !a.essential);
  const single = optional.filter((a) => a.w >= over).sort((a, b) => a.w - b.w)[0];
  if (single) return [single];
  const order = [...optional.sort((a, b) => b.w - a.w), ...running.filter((a) => a.essential).sort((a, b) => b.w - a.w)];
  const off: Appliance[] = [];
  for (const a of order) {
    if (used <= bandW) break;
    off.push(a);
    used -= a.w;
  }
  return off;
}

/** "कूलर और मिक्सी" / "Cooler and mixer". */
export function applianceList(items: Appliance[], lang: Lang) {
  const names = items.map((a) => a[lang]);
  const and = lang === "hi" ? " और " : lang === "mr" ? " आणि " : " and ";
  return names.length <= 1 ? names.join("") : `${names.slice(0, -1).join(", ")}${and}${names[names.length - 1]}`;
}

/**
 * Meter-trip message. "after": the meter has tripped (SMS/chat after the event). "if": before any trip,
 * on the status page: conditional wording ("अगर … तो …"), never claiming a trip that has not happened.
 */
export function tripText(lang: Lang, offItem: string, bandW = BAND_W, mode: "after" | "if" = "after") {
  if (mode === "if") {
    if (lang === "hi") return `अगर इस्तेमाल ${bandW}W से ज़्यादा हुआ तो मीटर बंद (ट्रिप) हो जाएगा। तब ${offItem} बंद करें। 5 मिनट में बिजली अपने आप लौट आएगी।`;
    if (lang === "mr") return `वापर ${bandW}W पेक्षा जास्त झाला तर मीटर बंद (ट्रिप) होईल. तेव्हा ${offItem} बंद करा. 5 मिनिटांत वीज आपोआप परत येईल.`;
    return `If use goes above ${bandW} W, the meter trips. Then turn off the ${offItem.toLowerCase()}. Power returns automatically in 5 min.`;
  }
  if (lang === "hi") return `आपका मीटर बंद (ट्रिप) हुआ क्योंकि इस्तेमाल ${bandW}W से ज़्यादा हुआ। ${offItem} बंद करें। 5 मिनट में बिजली अपने आप लौट आएगी।`;
  if (lang === "mr") return `तुमचा मीटर बंद (ट्रिप) झाला कारण वापर ${bandW}W पेक्षा जास्त झाला. ${offItem} बंद करा. 5 मिनिटांत वीज आपोआप परत येईल.`;
  return `Your meter tripped because use went above ${bandW} W. Turn off the ${offItem.toLowerCase()}. Power returns automatically in 5 min.`;
}
