// Replays route geometry: ?sim=1&speed=30&noise=5&scenario=normal|wrongturn|gpsdrop|netdrop (PLAN.md §7.4). Owner: agent E.
export function start(route, { speedKmh = 30, noiseM = 5, scenario = 'normal' } = {}) {
  throw new Error('not implemented: simulator.start');
}

export function stop() {
  throw new Error('not implemented: simulator.stop');
}
