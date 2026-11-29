// "where to?" search box + the sheet of places chiku is offering
import * as api from '../api.js';
import { emit, on } from '../bus.js';
import { icon } from './icons.js';
import { fmtDist, scriptLang } from './hud.js';

const AHMEDABAD = { lat: 23.0225, lon: 72.5714 };
// the address often repeats the name first, skip that part
const short = (addr = '', name = '') => addr.split(',').map((s) => s.trim()).filter((s) => s && s !== name).slice(0, 2).join(', ');
const esc = (s = '') => String(s).replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

function row(c, i, tag) {
  const dist = c.dist_m != null ? `<span class="dist">${fmtDist(c.dist_m)}</span>` : '';
  return `<${tag} class="place" data-i="${i}" ${tag === 'li' ? `role="option" id="sugg-${i}"` : 'type="button"'}>
    <span class="idx" aria-hidden="true">${tag === 'li' ? icon('pin') : i + 1}</span>
    <span class="what"><span class="name" lang="${scriptLang(c.name)}">${esc(c.name)}</span><span class="addr" lang="${scriptLang(c.address)}">${esc(short(c.address, c.name))}</span></span>
    ${dist}</${tag}>`;
}

let _init = false;
export function init() {
  if (_init) return;
  _init = true;
  const $ = (id) => document.getElementById(id);
  const box = $('search'), q = $('q'), list = $('sugg'), clear = $('q-clear'), note = $('sugg-note');
  let near = null, results = [], active = -1, seq = 0, timer = null;
  let phase = 'IDLE', offered = [];

  $('q-icon').innerHTML = icon('search');
  clear.innerHTML = icon('close');
  on('gps:fix', ({ lat, lon }) => { near = { lat, lon }; });

  const say = (text) => { note.textContent = text; note.hidden = !text; };
  const close = () => { list.hidden = true; list.innerHTML = ''; results = []; active = -1; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); say(''); };
  const mark = (i) => {
    active = i;
    list.querySelectorAll('.place').forEach((el, k) => el.setAttribute('aria-selected', String(k === i)));
    if (i >= 0) q.setAttribute('aria-activedescendant', `sugg-${i}`); else q.removeAttribute('aria-activedescendant');
  };
  const pick = (i) => {
    const c = results[i];
    if (!c) return;
    q.value = c.name;
    close();
    q.blur();
    emit('ui:destination', { candidate: c });
  };

  async function lookup(text) {
    const mine = ++seq;
    say('looking…');
    try {
      const lang = $('set-lang')?.value || 'en';
      const { candidates = [] } = await api.geocode(text, near ?? AHMEDABAD, lang);
      if (mine !== seq) return;
      results = candidates.slice(0, 3);
      list.innerHTML = results.map((c, i) => row(c, i, 'li')).join('');
      list.hidden = !results.length;
      q.setAttribute('aria-expanded', String(!!results.length));
      say(results.length ? '' : 'no place by that name nearby');
      mark(-1);
    } catch {
      if (mine === seq) { close(); say('couldn’t search, check your connection'); }
    }
  }

  q.addEventListener('input', () => {
    clearTimeout(timer);
    box.classList.toggle('has-text', !!q.value);
    const text = q.value.trim();
    if (text.length < 2) { seq++; return close(); }
    timer = setTimeout(() => lookup(text), 300);
  });
  q.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' && results.length) { e.preventDefault(); mark((active + 1) % results.length); }
    else if (e.key === 'ArrowUp' && results.length) { e.preventDefault(); mark((active - 1 + results.length) % results.length); }
    else if (e.key === 'Enter' && results.length) { e.preventDefault(); pick(Math.max(0, active)); }
    else if (e.key === 'Escape') { if (!list.hidden) close(); else { q.value = ''; box.classList.remove('has-text'); q.blur(); } }
  });
  // pointerdown so the pick lands before the input blurs
  list.addEventListener('pointerdown', (e) => {
    const el = e.target.closest('.place');
    if (el) { e.preventDefault(); pick(Number(el.dataset.i)); }
  });
  clear.onclick = () => { q.value = ''; box.classList.remove('has-text'); seq++; close(); q.focus(); };
  document.addEventListener('pointerdown', (e) => { if (!box.contains(e.target)) close(); });

  // candidate sheet: big numbered rows that match chiku's "first / second"
  const sheet = $('sheet'), rows = $('sheet-list');
  const render = () => {
    const show = phase === 'AWAITING_CONFIRM' && offered.length > 0;
    if (show) rows.innerHTML = offered.map((c, i) => row(c, i, 'button')).join('');
    sheet.hidden = !show;
  };
  rows.addEventListener('click', (e) => {
    const el = e.target.closest('.place');
    if (!el) return;
    sheet.hidden = true;
    emit('ui:pick', { index: Number(el.dataset.i) });
  });
  $('sheet-cancel').onclick = () => { sheet.hidden = true; offered = []; emit('ui:cancel', {}); };
  on('candidates', ({ list: l }) => { offered = (l || []).slice(0, 3); render(); });
  on('phase', ({ phase: p }) => {
    phase = p;
    render();
    if (p === 'NAVIGATING') { close(); q.value = ''; box.classList.remove('has-text'); }
  });
}
