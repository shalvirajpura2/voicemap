// Client-side system phrases en/hi/gu (PLAN.md §7.3). Owner: agent B.
// spoken lines never say the buddy's own name, so its echo can't pass the name check
export const PHRASES = {
  en: {
    greet: 'Namaste! I\'m here to guide you.',
    where_to: 'Where do you want to go?',
    rerouting: 'No problem, finding a new route.',
    wrong_way: 'You seem to be going the wrong way. Make a U-turn when safe.',
    gps_weak: 'GPS is weak right now, please follow the road signs.',
    net_down: 'The network is down. I\'ll find a new route once it\'s back.',
    arrived: 'You have arrived.',
    arrived_left: 'You have arrived. Your destination is on your left.',
    arrived_right: 'You have arrived. Your destination is on your right.',
    mic_denied: 'I can\'t hear you. Please allow the microphone.',
    key_not_set: 'Running in basic mode, so the voice may sound simpler.',
    didnt_catch: 'Sorry, I didn\'t catch that. Please say it again.',
    confirm_start: '{name}, {dist} away. Shall I start?',
  },
  hi: {
    greet: 'नमस्ते! रास्ता बताने के लिए मैं तैयार हूँ।',
    where_to: 'कहाँ चलना है?',
    rerouting: 'कोई बात नहीं, नया रास्ता ढूँढते हैं।',
    wrong_way: 'लगता है हम उल्टी दिशा में जा रहे हैं। मौका देखकर यू-टर्न ले लीजिए।',
    gps_weak: 'अभी GPS कमज़ोर है, सड़क के बोर्ड देखकर चलिए।',
    net_down: 'नेटवर्क चला गया है। नेटवर्क आते ही नया रास्ता ढूँढ लेंगे।',
    arrived: 'आप पहुँच गए।',
    arrived_left: 'आप पहुँच गए। आपकी मंज़िल बाईं ओर है।',
    arrived_right: 'आप पहुँच गए। आपकी मंज़िल दाईं ओर है।',
    mic_denied: 'आपकी आवाज़ नहीं आ रही। कृपया माइक की इजाज़त दीजिए।',
    key_not_set: 'अभी बेसिक मोड चल रहा है, आवाज़ थोड़ी सादी लगेगी।',
    didnt_catch: 'माफ़ कीजिए, समझ नहीं आया। एक बार फिर बोलिए।',
    confirm_start: '{name}, {dist} दूर है। चलें?',
  },
  gu: {
    greet: 'નમસ્તે! રસ્તો બતાવવા હું તૈયાર છું.',
    where_to: 'ક્યાં જવું છે?',
    rerouting: 'કોઈ વાંધો નહીં, નવો રસ્તો શોધીએ.',
    wrong_way: 'લાગે છે આપણે ઊંધી દિશામાં જઈ રહ્યા છીએ. મોકો જોઈને યુ-ટર્ન લઈ લો.',
    gps_weak: 'અત્યારે GPS નબળું છે, રસ્તાના બોર્ડ જોઈને ચાલો.',
    net_down: 'નેટવર્ક જતું રહ્યું છે. નેટવર્ક આવતાં જ નવો રસ્તો શોધી લઈશું.',
    arrived: 'તમે પહોંચી ગયા.',
    arrived_left: 'તમે પહોંચી ગયા. તમારી મંઝિલ ડાબી બાજુ છે.',
    arrived_right: 'તમે પહોંચી ગયા. તમારી મંઝિલ જમણી બાજુ છે.',
    mic_denied: 'તમારો અવાજ નથી આવતો. કૃપા કરીને માઈકની પરવાનગી આપો.',
    key_not_set: 'અત્યારે બેસિક મોડ ચાલુ છે, અવાજ થોડો સાદો લાગશે.',
    didnt_catch: 'માફ કરજો, સમજાયું નહીં. ફરી એક વાર બોલો.',
    confirm_start: '{name}, {dist} દૂર છે. ચાલો, નીકળીએ?',
  },
};

// missing key in a lang falls back to english; missing vars become '' so we never speak "{name}"
export function t(key, lang, vars = {}) {
  const s = PHRASES[lang]?.[key] ?? PHRASES.en[key] ?? '';
  return s.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? '')).replace(/\s+/g, ' ').trim();
}
