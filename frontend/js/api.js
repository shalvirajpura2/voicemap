// fetch wrappers for the backend api. types mirror backend/app/schemas.py.
/** @typedef {{lat:number, lon:number}} LatLon */
/** @typedef {{name:string, address:string, lat:number, lon:number, dist_m:number|null}} Candidate */
/** @typedef {{prepare:string, approach:string, now:string|null, continue:string|null}} StepText */
/** @typedef {{name:string, kind:string, lat:number, lon:number, side:'left'|'right', position:'before'|'after'|'at', dist_m:number}} Landmark */
/** @typedef {{i:number, at_m:number, type:string, modifier:string|null, exit:number|null, lat:number, lon:number,
 *   bearing_before:number, bearing_after:number, road_name:string, road_ref:string, landmark:Landmark|null,
 *   bridge_hint:'up'|'below'|null, fallback_text:string, text:StepText}} Step */
/** @typedef {{route_id:string, mode:string, provider:string, distance_m:number, duration_s:number,
 *   geometry:[number,number][], cum_m:number[], steps:Step[], bridges:object[], pois:object[],
 *   dest_side:'left'|'right'|null, warnings:string[]}} Route */
/** @typedef {{at_m:number, off_m:number, seg_i:number, step_i:number, speed_mps:number|null, heading:number|null,
 *   accuracy_m:number|null, lat:number, lon:number, t:number}} Progress */

export class ApiError extends Error {
  constructor(status, body) { super(body?.error || `HTTP ${status}`); this.status = status; this.body = body; }
}

async function req(path, { method = 'GET', json, form, timeout = 8000, raw = false } = {}) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), timeout);
  try {
    const res = await fetch(path, {
      method, signal: ctrl.signal,
      headers: json ? { 'Content-Type': 'application/json' } : undefined,
      body: json ? JSON.stringify(json) : form,
    });
    if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null));
    return raw ? res : res.json();
  } finally { clearTimeout(t); }
}

export const health = () => req('/api/health');
/** @returns {Promise<{candidates: Candidate[]}>} */
export const geocode = (query, near, lang) => req('/api/geocode', { method: 'POST', json: { query, near, lang } });
/** @returns {Promise<Route>} */
export const route = (body) => req('/api/route', { method: 'POST', json: body, timeout: 15000 });
export const routeText = (id, lang) => req(`/api/route/${id}/text?lang=${lang}`, { timeout: 10000 });
export const where = (lat, lon, lang) => req('/api/where', { method: 'POST', json: { lat, lon, lang } });
export const turn = (body) => req('/api/turn', { method: 'POST', json: body, timeout: 6000 });
export function stt(wavBlob, langHint) {
  const form = new FormData();
  form.append('audio', wavBlob, 'speech.wav');
  form.append('lang_hint', langHint);
  return req('/api/stt', { method: 'POST', form, timeout: 6000 });
}
/** @returns {Promise<Blob>} 503 ApiError when no TTS key -> caller uses speechSynthesis */
export async function tts(text, lang) {
  const res = await req('/api/tts', { method: 'POST', json: { text, lang }, timeout: 2500, raw: true });
  return res.blob();
}
