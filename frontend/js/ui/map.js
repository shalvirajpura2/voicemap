// MapLibre GL, one renderer for Ola (proxied) and OpenFreeMap styles (PLAN.md §7.5). Owner: agent E.
let map;
let routeGeom = null, user = null, pins = [], following = false;

export function init(el, styleUrl, [lat, lon]) {
  // maplibregl needs absolute URLs for styles served by our backend
  const style = styleUrl.startsWith('/') ? location.origin + styleUrl : styleUrl;
  map = new maplibregl.Map({ container: el, style, center: [lon, lat], zoom: 13, attributionControl: true });
  // a style swap (language change) wipes our layers, so put them back
  map.on('style.load', drawRoute);
  return map;
}

function drawRoute() {
  if (!map || !routeGeom) return;
  if (!map.isStyleLoaded()) return void map.once('idle', drawRoute);
  const data = { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: routeGeom.map(([la, lo]) => [lo, la]) } };
  const src = map.getSource('vm-route');
  if (src) return void src.setData(data);
  map.addSource('vm-route', { type: 'geojson', data });
  const layout = { 'line-join': 'round', 'line-cap': 'round' };
  map.addLayer({ id: 'vm-route-casing', type: 'line', source: 'vm-route', layout, paint: { 'line-color': '#04121f', 'line-width': 12 } });
  map.addLayer({ id: 'vm-route', type: 'line', source: 'vm-route', layout, paint: { 'line-color': '#38bdf8', 'line-width': 7 } });
}

export function setRoute(geometry) {
  routeGeom = geometry?.length ? geometry : null;
  drawRoute();
  if (map && routeGeom && !following) {
    const b = new maplibregl.LngLatBounds();
    routeGeom.forEach(([la, lo]) => b.extend([lo, la]));
    map.fitBounds(b, { padding: 48, duration: 0 });
  }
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
    map.easeTo({ center: [lon, lat], bearing: heading ?? map.getBearing(), pitch: 45, zoom: Math.max(map.getZoom(), 16), duration: 900 });
  }
}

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
  following = !!on;
  if (!map) return;
  if (following && user) {
    map.easeTo({ center: user.getLngLat(), pitch: 45, zoom: 16, bearing: user.getRotation(), duration: 600 });
  } else if (!following) {
    map.easeTo({ pitch: 0, bearing: 0, duration: 600 });
  }
}
