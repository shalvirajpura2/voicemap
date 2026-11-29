// MapLibre GL, one renderer for Ola (proxied) and OpenFreeMap styles (PLAN.md §7.5). Owner: agent E.
let map;

export function init(el, styleUrl, [lat, lon]) {
  // maplibregl needs absolute URLs for styles served by our backend
  const style = styleUrl.startsWith('/') ? location.origin + styleUrl : styleUrl;
  map = new maplibregl.Map({ container: el, style, center: [lon, lat], zoom: 13, attributionControl: true });
  return map;
}

export function setRoute(geometry) { throw new Error('not implemented: map.setRoute'); }
export function setUser(lat, lon, heading) { throw new Error('not implemented: map.setUser'); }
export function setPins(landmarks) { throw new Error('not implemented: map.setPins'); }
export function follow(on) { throw new Error('not implemented: map.follow'); }
