// PURE: snap a fix to the route (PLAN.md §7.1). Owner: agent E. Tested in tests/progress.test.js.
const R = 6371008.8;
const RAD = Math.PI / 180;
const ALPHA = 0.4;

// [lat, lon] pairs, equirectangular is plenty at city scale
export function dist(a, b) {
  const x = (b[1] - a[1]) * Math.cos(((a[0] + b[0]) / 2) * RAD);
  return Math.hypot(x, b[0] - a[0]) * RAD * R;
}

export function bearing(a, b) {
  const x = (b[1] - a[1]) * Math.cos(((a[0] + b[0]) / 2) * RAD);
  return (Math.atan2(x, b[0] - a[0]) / RAD + 360) % 360;
}

export const angleDiff = (a, b) => ((a - b + 540) % 360) - 180;

// move `m` metres from p along bearing `deg`
export function offset([lat, lon], deg, m) {
  const dy = (m * Math.cos(deg * RAD)) / R / RAD;
  const dx = (m * Math.sin(deg * RAD)) / (R * Math.cos(lat * RAD)) / RAD;
  return [lat + dy, lon + dx];
}

const num = (x) => (typeof x === 'number' && Number.isFinite(x) ? x : null);
const ema = (prev, x) => (prev == null ? x : prev + ALPHA * (x - prev));

function search(p, route, lo, hi) {
  const g = route.geometry, cum = route.cum_m;
  const kx = Math.cos(p[0] * RAD) * RAD * R, ky = RAD * R;
  const out = [];
  for (let i = lo; i <= hi; i++) {
    const ax = (g[i][1] - p[1]) * kx, ay = (g[i][0] - p[0]) * ky;
    const bx = (g[i + 1][1] - p[1]) * kx, by = (g[i + 1][0] - p[0]) * ky;
    const vx = bx - ax, vy = by - ay, len2 = vx * vx + vy * vy;
    const t = len2 ? Math.min(1, Math.max(0, -(ax * vx + ay * vy) / len2)) : 0;
    out.push({
      i, d: Math.hypot(ax + t * vx, ay + t * vy),
      at: cum[i] + t * (cum[i + 1] - cum[i]),
      brg: (Math.atan2(vx, vy) / RAD + 360) % 360,
    });
  }
  return out;
}

const nearest = (cands) => cands.reduce((a, b) => (b.d < a.d ? b : a));

/** @returns {import('../api.js').Progress} */
export function snap(fix, route, hint = null) {
  const p = [fix.lat, fix.lon];
  const prev = hint ? [hint.lat, hint.lon] : null;
  const moved = prev ? dist(prev, p) : 0;
  const dt = hint ? (fix.t - hint.t) / 1000 : 0;

  let speed = num(fix.speed_mps) ?? (dt > 0 ? moved / dt : null);
  speed = speed == null ? hint?.speed_mps ?? null : ema(hint?.speed_mps, speed);

  // browsers report NaN heading when standing still
  let heading = num(fix.heading) ?? (moved > 3 ? bearing(prev, p) : null);
  if (heading == null) heading = hint?.heading ?? null;
  else if (hint?.heading != null) heading = (hint.heading + ALPHA * angleDiff(heading, hint.heading) + 360) % 360;

  const last = route.geometry.length - 2;
  let cands = [];
  if (hint && last >= 0) {
    cands = search(p, route, Math.max(0, hint.seg_i - 5), Math.min(last, hint.seg_i + 60));
  }
  // nothing close in the window, so we may have jumped (reroute, tunnel): search everything
  if (!cands.length || nearest(cands).d > 60) cands = search(p, route, 0, Math.max(0, last));

  let best = nearest(cands);
  if (heading != null) {
    // flyover vs service road: same distance, opposite or skewed bearing
    const fits = cands.filter((c) => c.d <= best.d + 15 && Math.abs(angleDiff(c.brg, heading)) <= 40);
    if (fits.length) best = nearest(fits);
  }

  const steps = route.steps;
  let step_i = steps.findIndex((s) => s.at_m > best.at);
  if (step_i < 0) step_i = steps.length - 1;

  return {
    at_m: best.at, off_m: best.d, seg_i: best.i, step_i,
    speed_mps: speed, heading, accuracy_m: num(fix.accuracy_m),
    lat: fix.lat, lon: fix.lon, t: fix.t,
  };
}
