// Client-side system phrases en/hi/gu (PLAN.md §7.3). Owner: agent B.
// Keys: greet, where_to, rerouting, wrong_way, gps_weak, net_down, arrived, mic_denied, key_not_set, didnt_catch
export const PHRASES = { en: {}, hi: {}, gu: {} };

export function t(key, lang, vars = {}) {
  throw new Error('not implemented: i18n.t');
}
