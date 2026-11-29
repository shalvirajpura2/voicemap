// Instruction card + status chips (PLAN.md §7.5). Owner: agent E.
export function status(key, state, note = '') {
  const el = document.querySelector(`.chip[data-key="${key}"]`);
  if (!el) return;
  el.className = `chip ${state}`;
  el.textContent = `${el.textContent.split(' ')[0]} ${note}`.trim();
}

export function instruction(text, sub = '', arrow = '↑') {
  document.getElementById('instruction').textContent = text;
  document.getElementById('sub').textContent = sub;
  document.getElementById('arrow').textContent = arrow;
}
