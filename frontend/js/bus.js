// Tiny pub/sub. Events are listed in PLAN.md §4.3.
const target = new EventTarget();

export function on(type, fn) {
  const h = (e) => fn(e.detail);
  target.addEventListener(type, h);
  return () => target.removeEventListener(type, h);
}

export function emit(type, detail = {}) {
  target.dispatchEvent(new CustomEvent(type, { detail }));
}
