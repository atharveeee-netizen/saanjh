export type Lang = "en" | "hi" | "mr";
export const LANGS: { value: Lang; label: string }[] = [
  { value: "en", label: "English" }, { value: "hi", label: "हिंदी" }, { value: "mr", label: "मराठी" },
];
export const REVIEW_NOTE = "Hindi and Marathi text reviewed by Claude; native-speaker review still required before pilot.";

type Dict = Record<string, string>;
const en: Dict = {
  today: "Today", enrol: "Enrol", install: "Install", battery: "Battery", payouts: "Payouts",
  next_window: "Next load-shedding window", homes_to_call: "Homes to call or visit", open_complaints: "Open complaints",
  battery_status: "Community battery", charged: "charged", power: "Power",
  offline: "Offline", online: "Online", waiting_sync: "waiting to sync", syncing: "Syncing…", synced: "All changes synced",
  sync_now: "Sync now", example_data: "Example data",
  consent: "Consent", consent_read: "I read the consent aloud in the household's language and they agreed",
  consent_script_title: "Read this aloud", record_consent: "Attach consent recording",
  has_inverter: "Does the home have an inverter?", yes: "Yes", no: "No",
  tariff: "Tariff category", tariff_hint: "From DISCOM billing category (read-only, filled after sync)",
  tariff_pending: "Filled from DISCOM billing after sync",
  critical: "Critical load", critical_reason: "Reason (medical device, shop fridge)", nameplate: "Inverter nameplate photo",
  meter_no: "Smart meter number", save_enrol: "Enrol household", enrolled: "Household enrolled",
  enrolled_body: "Saved on this phone. It will sync when the network returns.",
  no_inverter_note: "No relay needed. The home gets the 500 W essential band during load-shedding and can choose 750 W or opt out by USSD.",
  install_title: "Install relay node", install_done: "Installation recorded", record_install: "Record installation",
  step_isolate: "Switch off the inverter's mains supply at the MCB. Check with a tester that no power is coming.",
  step_nc: "With the node switched off, check that mains still reaches the inverter (the relay lets power through when off).",
  step_wire: "Connect in one line: mains → relay → inverter. Close the cover.",
  step_test: "Switch on the node and run the test from the app: the inverter moves to battery, then back to mains.",
  step_photo: "Take a photo of the finished installation",
  temperature: "Temperature", alarms: "Alarms", none: "None", last_inspection: "Last inspection",
  next_maintenance: "Next maintenance due", credits_month: "Credits for inverter owners this month", operator_fee: "Your fee this month",
  home_on: "Your home has power.", essentials_until: "Essentials only until", what_fits: "What fits in your band",
  battery_kept: "Your inverter battery is kept above 70% for your own backup.", credits: "Credits",
  compensation: "Compensation for hours on the band", compensation_note: "Rate set by the DISCOM; amount shown once approved.",
  select: "Select", ussd_menu: "USSD menu", home_type: "Home type (demo)", with_inverter: "With inverter", without_inverter: "Without inverter",
  stop_title: "Stop lending your inverter", stop_before: "If you send STOP: from the next load-shedding your inverter will not be used and you will not earn credits. The 500 W band still applies to every home.",
  stop_button: "Send STOP", stop_done: "STOP recorded. Your inverter will not be used from the next load-shedding. Send START to join again.",
  start_button: "Send START", start_done: "You have joined again.", ok: "OK",
  start_before: "If you send START: from the next load-shedding a little of your inverter battery is used (never below 70%) and you earn credits.",
  start_before_noinv: "If you send START: you are back on the 500 W essential band.",
  choice_title: "Your band choice", choice_750: "Choose the 750 W band", choice_750_before: "750 W band: a cooler also fits. In a deep load-shedding the gateway may still lower you to 500 W.",
  choice_out: "Opt out of the essential band", choice_out_before: "If you opt out: during load-shedding your home may be fully disconnected instead (homes take turns).",
  confirm: "Confirm", cancel: "Go back", choice_750_done: "Your band is 750 W from the next load-shedding.",
  choice_out_done: "You are out of the essential band. During load-shedding your power may be fully cut. Send START to come back.",
  trip_title: "If the meter trips",
  within_band: "You are within your band: the meter will not trip.",
  compensation_amount: "Modelled compensation for capped homes, per month",
  operator_title: "Local operator",
  honorarium: "Your honorarium per enrolment",
  stop_noinv_warning: "No inverter at home? Then STOP takes you off the essential band: in load-shedding your power may be fully cut.",
  meter_invalid: "Enter the 8–12 digit number printed on the meter.", meter_hint: "8–12 digits",
  tenure: "Is the house their own or rented?", owner: "Own house", tenant: "Rented",
  owner_consent: "The house owner also agreed (needed before a relay is wired in a rented house)",
  owner_contact: "Owner's name and phone", owner_needed: "For a rented house with an inverter, record the owner's agreement first.",
  sent_local: "Demo – no server; kept in local sent log", sent_local_short: "Demo · kept on phone", sent_log: "Sent log on this phone", attached: "Attached",
};
const hi: Dict = {
  today: "आज", enrol: "नामांकन", install: "रिले लगाना", battery: "बैटरी", payouts: "भुगतान",
  next_window: "अगली बिजली कटौती", homes_to_call: "जिन घरों में फोन करना है या जाना है", open_complaints: "खुली शिकायतें",
  battery_status: "सामुदायिक बैटरी", charged: "चार्ज", power: "बिजली",
  offline: "ऑफ़लाइन", online: "ऑनलाइन", waiting_sync: "भेजना बाकी", syncing: "भेज रहे हैं…", synced: "सब भेज दिया गया",
  sync_now: "अभी भेजें", example_data: "उदाहरण",
  consent: "सहमति", consent_read: "मैंने परिवार की भाषा में सहमति पढ़कर सुनाई और उन्होंने हाँ कहा",
  consent_script_title: "यह पढ़कर सुनाएँ", record_consent: "सहमति की रिकॉर्डिंग जोड़ें",
  has_inverter: "क्या घर में इन्वर्टर है?", yes: "हाँ", no: "नहीं",
  tariff: "बिल की श्रेणी", tariff_hint: "बिजली विभाग के बिल रिकॉर्ड से (बदल नहीं सकते, भेजने के बाद भरेगा)",
  tariff_pending: "भेजने के बाद बिजली विभाग के बिल से भरेगा",
  critical: "ज़रूरी उपकरण (जैसे मेडिकल मशीन)", critical_reason: "कारण (मेडिकल उपकरण, दुकान का फ्रिज)", nameplate: "इन्वर्टर की प्लेट की फोटो",
  meter_no: "स्मार्ट मीटर नंबर", save_enrol: "घर का नामांकन करें", enrolled: "घर का नामांकन हो गया",
  enrolled_body: "इस फोन में सेव हो गया। नेटवर्क आने पर भेज दिया जाएगा।",
  no_inverter_note: "रिले की ज़रूरत नहीं। कटौती में घर को 500 W ज़रूरी बिजली मिलेगी। *XXX# मिलाकर 750 W चुन सकते हैं या बाहर हो सकते हैं।",
  install_title: "रिले नोड लगाएँ", install_done: "रिले लगाना दर्ज हुआ", record_install: "रिले लगाना दर्ज करें",
  step_isolate: "MCB से इन्वर्टर की मेन बिजली बंद करें। टेस्टर से जाँचें कि बिजली नहीं आ रही।",
  step_nc: "नोड बंद रखकर देखें कि इन्वर्टर तक मेन बिजली अब भी पहुँच रही है (बंद होने पर रिले बिजली जाने देता है)।",
  step_wire: "एक ही लाइन में जोड़ें: मेन → रिले → इन्वर्टर। कवर बंद करें।",
  step_test: "नोड चालू करें और ऐप से टेस्ट चलाएँ: इन्वर्टर बैटरी पर जाए, फिर मेन पर लौटे।",
  step_photo: "लगे हुए रिले की फोटो लें",
  temperature: "तापमान", alarms: "अलार्म", none: "कोई नहीं", last_inspection: "पिछली जाँच",
  next_maintenance: "अगली देखभाल", credits_month: "इस महीने इन्वर्टर वालों का क्रेडिट", operator_fee: "इस महीने आपका मानदेय",
  home_on: "आपके घर में बिजली है।", essentials_until: "तक सिर्फ़ ज़रूरी उपकरण चलाएँ", what_fits: "आपकी सीमा में क्या चल सकता है",
  battery_kept: "आपकी इन्वर्टर बैटरी आपके अपने बैकअप के लिए 70% से ऊपर रखी जाती है।", credits: "क्रेडिट",
  compensation: "सीमा पर रहे समय की भरपाई", compensation_note: "दर बिजली विभाग तय करेगा; मंज़ूरी के बाद रकम पक्की होगी।",
  select: "चुनें", ussd_menu: "*XXX# मेनू", home_type: "घर का प्रकार (डेमो)", with_inverter: "इन्वर्टर वाला घर", without_inverter: "बिना इन्वर्टर का घर",
  stop_title: "इन्वर्टर से बिजली लेना बंद करें", stop_before: "STOP भेजने पर: अगली कटौती से आपका इन्वर्टर इस्तेमाल नहीं होगा और क्रेडिट नहीं मिलेगा। 500 W की सीमा सब घरों पर लागू रहेगी।",
  stop_button: "STOP भेजें", stop_done: "STOP दर्ज हुआ। अगली कटौती से आपका इन्वर्टर इस्तेमाल नहीं होगा। फिर जुड़ने के लिए START भेजें।",
  start_button: "START भेजें", start_done: "आप फिर से जुड़ गए।", ok: "ठीक है",
  start_before: "START भेजने पर: अगली कटौती से इन्वर्टर बैटरी की थोड़ी बिजली ली जाएगी (70% से नीचे नहीं) और क्रेडिट मिलेगा।",
  start_before_noinv: "START भेजने पर: आप फिर से 500 W ज़रूरी-बिजली सीमा पर होंगे।",
  choice_title: "आपकी सीमा का विकल्प", choice_750: "750 W सीमा चुनें", choice_750_before: "750 W सीमा: कूलर भी चल सकेगा। ज़्यादा कटौती में सीमा 500 W हो सकती है।",
  choice_out: "ज़रूरी-बिजली सीमा से बाहर हों", choice_out_before: "बाहर होने पर: कटौती में बारी आने पर आपके घर की बिजली पूरी कट सकती है।",
  confirm: "पक्का करें", cancel: "वापस", choice_750_done: "अगली कटौती से आपकी सीमा 750 W है।",
  choice_out_done: "आप ज़रूरी-बिजली सीमा से बाहर हैं। कटौती में बिजली पूरी कट सकती है। वापस आने के लिए START भेजें।",
  trip_title: "अगर मीटर बंद (ट्रिप) हो जाए",
  within_band: "आप अपनी सीमा में हैं: मीटर बंद नहीं होगा।",
  compensation_amount: "सीमा वाले घरों की अनुमानित भरपाई, हर महीने",
  operator_title: "बिजली सखी",
  honorarium: "हर नामांकन का आपका मानदेय",
  stop_noinv_warning: "घर में इन्वर्टर नहीं है? तब STOP भेजने पर आप ज़रूरी-बिजली सीमा से बाहर हो जाएँगे: कटौती में बिजली पूरी कट सकती है।",
  meter_invalid: "मीटर पर छपा 8 से 12 अंकों का नंबर लिखें।", meter_hint: "8 से 12 अंक",
  tenure: "घर अपना है या किराये का?", owner: "अपना घर", tenant: "किराये का",
  owner_consent: "मकान मालिक ने भी हाँ कहा (किराये के घर में रिले लगाने से पहले ज़रूरी)",
  owner_contact: "मकान मालिक का नाम और फोन", owner_needed: "किराये के घर में इन्वर्टर है तो पहले मालिक की सहमति दर्ज करें।",
  sent_local: "डेमो: सर्वर नहीं; इस फोन की भेजी-सूची में रखा", sent_local_short: "डेमो · फोन में रखा", sent_log: "इस फोन पर भेजी गई सूची", attached: "जुड़ा",
};
const mr: Dict = {
  today: "आज", enrol: "नोंदणी", install: "बसवणूक", battery: "बॅटरी", payouts: "मिळणारी रक्कम",
  next_window: "पुढील भारनियमन", homes_to_call: "ज्या घरांना फोन किंवा भेट द्यायची", open_complaints: "प्रलंबित तक्रारी",
  battery_status: "सामुदायिक बॅटरी", charged: "चार्ज", power: "वीज",
  offline: "ऑफलाइन", online: "ऑनलाइन", waiting_sync: "पाठवणे बाकी", syncing: "पाठवत आहे…", synced: "सर्व पाठवले",
  sync_now: "आता पाठवा", example_data: "उदाहरण",
  consent: "संमती", consent_read: "मी कुटुंबाच्या भाषेत संमती वाचून दाखवली आणि त्यांनी होकार दिला",
  consent_script_title: "हे वाचून दाखवा", record_consent: "संमतीचे रेकॉर्डिंग जोडा",
  has_inverter: "घरात इन्व्हर्टर आहे का?", yes: "हो", no: "नाही",
  tariff: "बिलाची श्रेणी", tariff_hint: "महावितरणच्या बिल नोंदीतून (बदलता येत नाही, पाठवल्यानंतर भरेल)",
  tariff_pending: "पाठवल्यानंतर महावितरणच्या बिलातून भरेल",
  critical: "अत्यावश्यक उपकरण (उदा. वैद्यकीय यंत्र)", critical_reason: "कारण (वैद्यकीय उपकरण, दुकानाचा फ्रिज)", nameplate: "इन्व्हर्टरच्या प्लेटचा फोटो",
  meter_no: "स्मार्ट मीटर क्रमांक", save_enrol: "घराची नोंदणी करा", enrolled: "घराची नोंदणी झाली",
  enrolled_body: "या फोनवर जतन झाले. नेटवर्क आल्यावर पाठवले जाईल.",
  no_inverter_note: "रिलेची गरज नाही. भारनियमनात घराला 500 W आवश्यक वीज मिळेल. *XXX# डायल करून 750 W निवडता येईल किंवा बाहेर पडता येईल.",
  install_title: "रिले नोड बसवा", install_done: "बसवणूक नोंदवली", record_install: "बसवणूक नोंदवा",
  step_isolate: "MCB वरून इन्व्हर्टरची मेन वीज बंद करा. टेस्टरने तपासा की वीज येत नाही.",
  step_nc: "नोड बंद ठेवून पाहा की इन्व्हर्टरला मेन वीज अजूनही मिळते (बंद असताना रिले वीज जाऊ देतो).",
  step_wire: "एकाच ओळीत जोडा: मेन → रिले → इन्व्हर्टर. कव्हर बंद करा.",
  step_test: "नोड सुरू करा आणि ॲपमधून चाचणी करा: इन्व्हर्टर बॅटरीवर जातो, मग मेनवर परततो.",
  step_photo: "पूर्ण बसवणुकीचा फोटो घ्या",
  temperature: "तापमान", alarms: "अलार्म", none: "काहीही नाही", last_inspection: "मागील तपासणी",
  next_maintenance: "पुढील देखभाल", credits_month: "या महिन्यात इन्व्हर्टरधारकांना मिळणारी रक्कम", operator_fee: "या महिन्याचे तुमचे मानधन",
  home_on: "तुमच्या घरी वीज आहे.", essentials_until: "पर्यंत फक्त आवश्यक उपकरणे वापरा", what_fits: "तुमच्या मर्यादेत काय चालेल",
  battery_kept: "तुमची इन्व्हर्टर बॅटरी तुमच्या स्वतःच्या बॅकअपसाठी 70% च्या वर ठेवली जाते.", credits: "क्रेडिट",
  compensation: "मर्यादेवर राहिलेल्या वेळेची भरपाई", compensation_note: "दर महावितरण ठरवेल; मंजुरीनंतर रक्कम पक्की होईल.",
  select: "निवडा", ussd_menu: "*XXX# मेनू", home_type: "घराचा प्रकार (डेमो)", with_inverter: "इन्व्हर्टर असलेले घर", without_inverter: "इन्व्हर्टर नसलेले घर",
  stop_title: "इन्व्हर्टरमधून वीज घेणे थांबवा", stop_before: "STOP पाठवल्यास: पुढच्या भारनियमनापासून तुमचा इन्व्हर्टर वापरला जाणार नाही आणि क्रेडिट मिळणार नाही. 500 W मर्यादा सर्व घरांना लागू राहील.",
  stop_button: "STOP पाठवा", stop_done: "STOP नोंदवले. पुढच्या भारनियमनापासून तुमचा इन्व्हर्टर वापरला जाणार नाही. पुन्हा सामील होण्यासाठी START पाठवा.",
  start_button: "START पाठवा", start_done: "तुम्ही पुन्हा सामील झालात.", ok: "ठीक आहे",
  start_before: "START पाठवल्यास: पुढच्या भारनियमनात इन्व्हर्टर बॅटरीतील थोडी वीज घेतली जाईल (70% च्या खाली नाही) आणि क्रेडिट मिळेल.",
  start_before_noinv: "START पाठवल्यास: तुम्ही पुन्हा 500 W आवश्यक-वीज मर्यादेवर असाल.",
  choice_title: "तुमच्या मर्यादेचा पर्याय", choice_750: "750 W मर्यादा निवडा", choice_750_before: "750 W मर्यादा: कूलरही चालेल. जास्त भारनियमनात मर्यादा 500 W होऊ शकते.",
  choice_out: "आवश्यक-वीज मर्यादेतून बाहेर पडा", choice_out_before: "बाहेर पडल्यास: भारनियमनात पाळी आल्यावर तुमच्या घरची वीज पूर्ण बंद होऊ शकते.",
  confirm: "नक्की करा", cancel: "मागे", choice_750_done: "पुढच्या भारनियमनापासून तुमची मर्यादा 750 W आहे.",
  choice_out_done: "तुम्ही आवश्यक-वीज मर्यादेतून बाहेर आहात. भारनियमनात वीज पूर्ण बंद होऊ शकते. परत येण्यासाठी START पाठवा.",
  trip_title: "मीटर बंद (ट्रिप) झाला तर",
  within_band: "तुम्ही तुमच्या मर्यादेत आहात: मीटर बंद होणार नाही.",
  compensation_amount: "मर्यादा असलेल्या घरांची अंदाजे भरपाई, दर महिना",
  operator_title: "सांझ दीदी",
  honorarium: "प्रत्येक नोंदणीचे तुमचे मानधन",
  stop_noinv_warning: "घरात इन्व्हर्टर नाही? तर STOP पाठवल्यास तुम्ही आवश्यक-वीज मर्यादेतून बाहेर पडाल: भारनियमनात वीज पूर्ण बंद होऊ शकते.",
  meter_invalid: "मीटरवर छापलेला 8 ते 12 अंकी क्रमांक लिहा.", meter_hint: "8 ते 12 अंक",
  tenure: "घर स्वतःचे आहे की भाड्याचे?", owner: "स्वतःचे घर", tenant: "भाड्याचे",
  owner_consent: "घरमालकानेही होकार दिला (भाड्याच्या घरात रिले बसवण्यापूर्वी आवश्यक)",
  owner_contact: "घरमालकाचे नाव आणि फोन", owner_needed: "भाड्याच्या घरात इन्व्हर्टर असल्यास आधी मालकाची संमती नोंदवा.",
  sent_local: "डेमो: सर्व्हर नाही; या फोनच्या पाठवलेल्या यादीत ठेवले", sent_local_short: "डेमो · फोनमध्ये ठेवले", sent_log: "या फोनवरील पाठवलेली यादी", attached: "जोडले",
};
const DICTS: Record<Lang, Dict> = { en, hi, mr };
export const t = (lang: Lang, key: string) => DICTS[lang][key] ?? en[key] ?? key;

/** Read-aloud consent script, in the household's language. */
export function consentScript(lang: Lang) {
  if (lang === "hi") return [
    "सांझ बिजली कटौती के समय आपके घर में ज़रूरी बिजली (पंखा, बल्ब, फ्रिज, फोन) चालू रखने की सेवा है।",
    "कटौती के समय आपके घर पर 500 वाट की सीमा लग सकती है। ज़्यादा चलाने पर मीटर 5 मिनट के लिए बंद हो सकता है।",
    "अगर घर में इन्वर्टर है, तो कटौती में उसकी बैटरी की थोड़ी बिजली इस्तेमाल हो सकती है; बैटरी 70% से नीचे नहीं जाएगी और आपको क्रेडिट मिलेगा।",
    "आपकी जानकारी सिर्फ़ इस सेवा के लिए इस्तेमाल होगी।",
    "आप कभी भी STOP (या रोकें) भेजकर या *XXX# मिलाकर बाहर हो सकते हैं। ध्यान दें: जिस घर में इन्वर्टर नहीं है, वह STOP भेजे तो कटौती में बारी आने पर उसकी बिजली पूरी कट सकती है।",
    "कोई सवाल हो तो अपनी बिजली सखी से पूछें। क्या आप सहमत हैं?",
  ];
  if (lang === "mr") return [
    "सांझ ही भारनियमनाच्या वेळी तुमच्या घरी आवश्यक वीज (पंखा, दिवे, फ्रिज, फोन) सुरू ठेवणारी सेवा आहे.",
    "भारनियमनाच्या वेळी तुमच्या घराला 500 वॅटची मर्यादा लागू शकते. जास्त वापरल्यास मीटर 5 मिनिटांसाठी बंद होऊ शकतो.",
    "घरात इन्व्हर्टर असल्यास भारनियमनात त्याच्या बॅटरीतील थोडी वीज वापरली जाऊ शकते; बॅटरी 70% च्या खाली जाणार नाही आणि तुम्हाला क्रेडिट मिळेल.",
    "तुमची माहिती फक्त या सेवेसाठी वापरली जाईल.",
    "तुम्ही कधीही STOP (किंवा थांबवा) पाठवून किंवा *XXX# डायल करून बाहेर पडू शकता. लक्षात ठेवा: ज्या घरात इन्व्हर्टर नाही, त्यांनी STOP पाठवल्यास भारनियमनात पाळी आल्यावर वीज पूर्ण बंद होऊ शकते.",
    "काही प्रश्न असल्यास तुमच्या सांझ दीदीला विचारा. तुम्हाला मान्य आहे का?",
  ];
  return [
    "SAANJH keeps essential power (fans, lights, fridge, phone) on in your home during load-shedding.",
    "During load-shedding your home may be limited to 500 watts. Using more can trip the meter for 5 minutes.",
    "If you have an inverter, a little of its battery may be used during load-shedding; it never goes below 70% and you earn credits.",
    "Your information is used only for this service.",
    "You can leave at any time by sending STOP or through USSD. Note: a home without an inverter that sends STOP leaves the essential band, so during load-shedding its power may be fully cut when its turn comes.",
    "Ask your local operator (Bijli Sakhi) if you have any question. Do you agree?",
  ];
}

const LOCALE: Record<Lang, string> = { en: "en-IN", hi: "hi-IN", mr: "mr-IN-u-nu-latn" };

/** "15 November 2023" in the chosen language (Latin digits throughout, as in the rest of the text). */
export function fmtDateLang(iso: string | null | undefined, lang: Lang) {
  if (!iso || !/^\d{4}-\d{2}-\d{2}/.test(iso)) return iso || "–";
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  return new Intl.DateTimeFormat(LOCALE[lang], { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).format(d);
}

/**
 * 12-hour local time as people say it: "शाम 7:30" (hi), "संध्याकाळी 7:30" (mr), "7:30 pm" (en).
 * "24:00" is midnight ("रात 12"). Input is "HH:MM"; anything else is returned unchanged.
 */
function clockParts(hhmm: string, lang: Lang, short = false): { period: string; t: string } | null {
  const m = /^(\d{1,2}):(\d{2})$/.exec(hhmm);
  if (!m) return null;
  const h24 = Number(m[1]) % 24, mm = m[2];
  const h = h24 % 12 === 0 ? 12 : h24 % 12;
  const t = mm === "00" ? `${h}` : `${h}:${mm}`;
  if (lang === "en") return { period: h24 < 12 ? "am" : "pm", t };
  const hi = h24 < 4 ? "रात" : h24 < 12 ? "सुबह" : h24 < 16 ? "दोपहर" : h24 < 20 ? "शाम" : "रात";
  // SMS and other compact places use the common short form "सायं." for the Marathi evening.
  const mr = h24 < 4 ? "रात्री" : h24 < 12 ? "सकाळी" : h24 < 16 ? "दुपारी" : h24 < 20 ? (short ? "सायं." : "संध्याकाळी") : "रात्री";
  return { period: lang === "hi" ? hi : mr, t };
}

export function clock12(hhmm: string, lang: Lang, short = false): string {
  const p = clockParts(hhmm, lang, short);
  if (!p) return hhmm;
  return lang === "en" ? `${p.t} ${p.period}` : `${p.period} ${p.t}`;
}

/** "रात 12 बजे तक" / "रात्री 12 पर्यंत" / "until 12 am": the end of a window, as people say it. */
export function clockUntil(hhmm: string, lang: Lang): string {
  if (lang === "hi") return `${clock12(hhmm, lang)} बजे तक`;
  if (lang === "mr") return `${clock12(hhmm, lang)} पर्यंत`;
  return `until ${clock12(hhmm, lang)}`;
}

/**
 * A time window with the period word said once when both ends share it.
 * Compact (`short`, SMS and small screens): "शाम 7:30–7:45" / "सायं. 7:30–7:45" / "7:30-7:45 pm" (English SMS
 * keep a hyphen: an en dash is not in GSM-7). Different periods: "शाम 7:15–रात 12" / "7:15 pm-12 am".
 * Long (chat, USSD): "शाम 7:30 से 7:45 बजे तक" / "संध्याकाळी 7:30 ते 7:45" / "7:30–7:45 pm".
 */
export function clockRange(s: string, e: string, lang: Lang, short = false): string {
  const a = clockParts(s, lang, short), b = clockParts(e, lang, short);
  const dash = lang === "en" && short ? "-" : "–";
  if (!a || !b) return `${s}${dash}${e}`;
  const same = a.period === b.period;
  if (lang === "en") return same ? `${a.t}${dash}${b.t} ${a.period}` : `${a.t} ${a.period}${dash}${b.t} ${b.period}`;
  const end = same ? b.t : `${b.period} ${b.t}`;
  if (short) return `${a.period} ${a.t}–${end}`;
  return lang === "hi" ? `${a.period} ${a.t} से ${end} बजे तक` : `${a.period} ${a.t} ते ${end}`;
}

/** Name of the local operator role in each language (the SHG member who enrols and helps homes). */
export const OPERATOR_TITLE: Record<Lang, string> = { en: "local operator (Bijli Sakhi)", hi: "बिजली सखी", mr: "सांझ दीदी" };
/** The DISCOM as households call it. */
export const DISCOM_WORD: Record<Lang, string> = { en: "the DISCOM", hi: "बिजली विभाग", mr: "महावितरण" };

/** Rupee amount with the ₹ sign and Indian digit grouping; "₹—" when unknown. Household screens hide unknown amounts instead. */
export function rupees(x: number | null | undefined) {
  if (x == null || !Number.isFinite(x)) return "₹—";
  return `₹${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(Math.round(x))}`;
}
