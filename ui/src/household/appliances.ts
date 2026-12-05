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

/** The sentence used everywhere for "what fits in 500 W". */
export function bandListText(lang: Lang, bandW = BAND_W) {
  if (lang === "hi") return `${bandW}W में: 2 पंखे + 3 LED बल्ब + फ्रिज + फोन चार्जिंग ≈ 350W। कूलर या मिक्सी चलाने से मीटर बंद (ट्रिप) हो सकता है।`;
  if (lang === "mr") return `${bandW}W मध्ये: 2 पंखे + 3 LED दिवे + फ्रिज + फोन चार्जिंग ≈ 350W. कूलर किंवा मिक्सर लावल्यास मीटर बंद (ट्रिप) होऊ शकतो.`;
  return `${bandW} W fits: 2 fans + 3 LED bulbs + fridge + phone charging ≈ 350 W. A cooler or mixer may trip the meter.`;
}

/** Message after a smart-meter trip under the essential band (the meter reconnects by itself). */
export function tripText(lang: Lang, offItem: string, bandW = BAND_W) {
  if (lang === "hi") return `आपका मीटर बंद (ट्रिप) हुआ क्योंकि इस्तेमाल ${bandW}W से ज़्यादा हुआ। ${offItem} बंद करें। 5 मिनट में बिजली अपने आप लौट आएगी।`;
  if (lang === "mr") return `तुमचा मीटर बंद (ट्रिप) झाला कारण वापर ${bandW}W पेक्षा जास्त झाला. ${offItem} बंद करा. 5 मिनिटांत वीज आपोआप परत येईल.`;
  return `Your meter tripped because use went above ${bandW} W. Turn off the ${offItem.toLowerCase()}. Power returns automatically in 5 min.`;
}
