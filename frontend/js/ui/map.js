// maplibre gl, one renderer for ola (proxied) and openfreemap styles.
import { emit } from '../bus.js';

const ACCENT = '#F5A524', CASING = '#3B2606';
let map;
let styled = false, routeGeom = null, user = null, pins = [], ends = [], following = false;

export function init(el, styleUrl, [lat, lon]) {
  // maplibregl needs absolute URLs for styles served by our backend
  const style = styleUrl.startsWith('/') ? location.origin + styleUrl : styleUrl;
  map = new maplibregl.Map({ container: el, style, center: [lon, lat], zoom: 13, attributionControl: { compact: true } });
  // a style swap (language change) wipes our layers, so put them back
  map.on('style.load', () => { styled = true; drawRoute(); quietPois(); });
  // a finger on the map means "let me look around": stop chasing the rider
  map.on('dragstart', () => setFollowing(false));
  // the panel beside/below the map changes size with its content
  globalThis.ResizeObserver && new ResizeObserver(() => map.resize()).observe(el);
  return map;
}

// shop and cafe icons only when you zoom right in; the route and our landmarks stay the loud bits
function quietPois() {
  for (const l of map.getStyle()?.layers ?? []) {
    if (!/poi/i.test(l.id) || /metro|rail|airport/.test(l.id)) continue;
    try { map.setLayerZoomRange(l.id, Math.max(l.minzoom ?? 0, 17), Math.max(l.maxzoom ?? 24, 18)); } catch (e) { console.warn('poi layer', l.id, e); }
  }
}

function setFollowing(on) {
  if (following === on) return;
  following = on;
  emit(on ? 'map:follow' : 'map:free', {});
}

function drawRoute() {
  if (!map || !routeGeom) return;
  // style.load calls us again, so no need to wait on 'idle' (it can fire before the style settles)
  if (!styled) return;
  const data = { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: routeGeom.map(([la, lo]) => [lo, la]) } };
  const src = map.getSource('vm-route');
  if (src) return void src.setData(data);
  map.addSource('vm-route', { type: 'geojson', data });
  const layout = { 'line-join': 'round', 'line-cap': 'round' };
  const w = (a, b) => ['interpolate', ['linear'], ['zoom'], 10, a, 17, b];
  map.addLayer({ id: 'vm-route-casing', type: 'line', source: 'vm-route', layout, paint: { 'line-color': CASING, 'line-width': w(6, 14) } });
  map.addLayer({ id: 'vm-route', type: 'line', source: 'vm-route', layout, paint: { 'line-color': ACCENT, 'line-width': w(3.5, 8) } });
}

function bounds() {
  const b = new maplibregl.LngLatBounds();
  routeGeom?.forEach(([la, lo]) => b.extend([lo, la]));
  ends.forEach((m) => b.extend(m.getLngLat()));
  if (user) b.extend(user.getLngLat());
  return b;
}

const pad = () => {
  const h = map.getContainer().clientHeight, w = map.getContainer().clientWidth;
  // keep the route clear of the search bar on top, the recenter pill below and the rail on the right
  return { top: Math.min(110, h * 0.2), bottom: Math.min(96, h * 0.16), left: Math.min(40, w * 0.1), right: Math.min(84, w * 0.2) };
};

export function setRoute(geometry) {
  routeGeom = geometry?.length ? geometry : null;
  drawRoute();
  if (!map || !routeGeom) return;
  if (!ends.length) {
    const [a, b] = [routeGeom[0], routeGeom.at(-1)];
    setEndpoints({ lat: a[0], lon: a[1] }, { lat: b[0], lon: b[1] });
  }
  if (!following) map.fitBounds(bounds(), { padding: pad(), duration: 0 });
}

function marker(cls, label, { lat, lon }) {
  const el = document.createElement('div');
  el.className = cls;
  el.setAttribute('aria-label', label);
  if (cls === 'vm-dest') el.innerHTML = '<span></span>';
  return new maplibregl.Marker({ element: el, anchor: cls === 'vm-dest' ? 'bottom' : 'center' }).setLngLat([lon, lat]).addTo(map);
}

// from may be null (start from wherever the route begins)
export function setEndpoints(from, to) {
  ends.forEach((m) => m.remove());
  ends = [];
  if (!map) return;
  const start = from ?? (routeGeom && { lat: routeGeom[0][0], lon: routeGeom[0][1] });
  if (start?.lat != null) ends.push(marker('vm-start', `start ${from?.name ?? ''}`.trim(), start));
  if (to?.lat != null) ends.push(marker('vm-dest', `destination ${to.name ?? ''}`.trim(), to));
}

export function setUser(lat, lon, heading) {
  if (!map) return;
  if (!user) {
    const el = document.createElement('div');
    el.className = 'vm-user';
    el.setAttribute('aria-label', 'you are here');
    user = new maplibregl.Marker({ element: el, rotationAlignment: 'map', pitchAlignment: 'map' }).setLngLat([lon, lat]).addTo(map);
  }
  user.setLngLat([lon, lat]);
  if (heading != null) user.setRotation(heading);
  if (following) {
    map.easeTo({ center: [lon, lat], bearing: heading ?? map.getBearing(), pitch: 45, zoom: Math.max(map.getZoom(), 16), padding: chase(), duration: 900 });
  }
}

// rider sits low in the frame so more road ahead is visible
const chase = () => ({ top: map.getContainer().clientHeight * 0.35, bottom: 0, left: 0, right: 0 });

export function setPins(landmarks = []) {
  pins.forEach((m) => m.remove());
  pins = [];
  if (!map) return;
  for (const lm of landmarks) {
    if (lm?.lat == null || lm?.lon == null) continue;
    const el = document.createElement('div');
    el.className = 'vm-pin';
    el.innerHTML = '<span class="dot"></span><span class="label"></span>';
    el.querySelector('.label').textContent = lm.name;
    pins.push(new maplibregl.Marker({ element: el, anchor: 'left' }).setLngLat([lm.lon, lm.lat]).addTo(map));
  }
}

export function follow(on) {
  setFollowing(!!on);
  if (!map) return;
  if (following && user) {
    map.easeTo({ center: user.getLngLat(), pitch: 45, zoom: 16, bearing: user.getRotation(), padding: chase(), duration: 600 });
  } else if (!following) {
    map.easeTo({ pitch: 0, bearing: 0, duration: 600 });
  }
}

export const zoomIn = () => map?.zoomIn({ duration: 250 });
export const zoomOut = () => map?.zoomOut({ duration: 250 });

// whole trip on screen: start, destination and the rider
export function overview() {
  if (!map || (!routeGeom && !user)) return;
  setFollowing(false);
  map.setPadding({ top: 0, bottom: 0, left: 0, right: 0 });
  map.fitBounds(bounds(), { padding: pad(), pitch: 0, bearing: 0, maxZoom: 16, duration: 700 });
}
