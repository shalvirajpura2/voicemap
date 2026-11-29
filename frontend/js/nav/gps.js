// watchPosition (high accuracy) or simulator source -> gps:fix (PLAN.md §4.3). Owner: agent E.
import { emit } from '../bus.js';

let watchId = null;
const finite = (x) => (Number.isFinite(x) ? x : null);

export const isSim = () => typeof location !== 'undefined' && new URLSearchParams(location.search).get('sim') === '1';

// in sim mode simulator.start(route) emits the fixes, so there's nothing to watch here
export function start({ sim = isSim() } = {}) {
  stop();
  if (sim) return;
  const geo = globalThis.navigator?.geolocation;
  if (!geo) return emit('status', { key: 'gps', state: 'off', note: 'no gps' });
  watchId = geo.watchPosition(
    ({ coords: c, timestamp }) => emit('gps:fix', {
      lat: c.latitude, lon: c.longitude, accuracy_m: finite(c.accuracy),
      speed_mps: finite(c.speed), heading: finite(c.heading), t: timestamp,
    }),
    (err) => emit('status', { key: 'gps', state: err.code === 1 ? 'off' : 'warn', note: err.code === 1 ? 'denied' : 'searching' }),
    { enableHighAccuracy: true, maximumAge: 0, timeout: 20000 },
  );
}

export function stop() {
  if (watchId != null) globalThis.navigator?.geolocation?.clearWatch(watchId);
  watchId = null;
}
