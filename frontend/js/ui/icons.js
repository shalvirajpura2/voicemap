// hand-drawn 24px stroke icons, all rounded. icon(name) -> svg string
const P = {
  // maneuvers (drawn pointing "up" = straight ahead)
  straight: '<path d="M12 20V5"/><path d="M6 11l6-6 6 6"/>',
  left: '<path d="M16 20v-7a4 4 0 0 0-4-4H5"/><path d="M9 5L5 9l4 4"/>',
  right: '<path d="M8 20v-7a4 4 0 0 1 4-4h7"/><path d="M15 5l4 4-4 4"/>',
  'slight left': '<path d="M15 20v-6L7.5 6.5"/><path d="M7 12.5V6h6.5"/>',
  'slight right': '<path d="M9 20v-6l7.5-7.5"/><path d="M10.5 6H17v6.5"/>',
  'sharp left': '<path d="M16 21V9a3.5 3.5 0 0 0-6-2.5L5.5 13"/><path d="M5 7.5V13h5.5"/>',
  'sharp right': '<path d="M8 21V9a3.5 3.5 0 0 1 6-2.5l4.5 6.5"/><path d="M19 7.5V13h-5.5"/>',
  // india drives on the left, so a u-turn swings right
  uturn: '<path d="M8 21V10a4 4 0 0 1 8 0v8"/><path d="M12.5 15l3.5 3.5 3.5-3.5"/>',
  // clockwise, the indian way round
  roundabout: '<path d="M11 21v-5a4 4 0 1 1 4-4h6"/><path d="M18 9l3 3-3 3"/>',
  arrive: '<path d="M6 21V4"/><path d="M6 4h12l-2.5 4.5L18 13H6"/>',
  reroute: '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4v5h-5"/>',
  chiku: '<path d="M20 12a8 8 0 0 1-11.7 7.1L4 20l1-4.2A8 8 0 1 1 20 12z"/>',
  // controls
  plus: '<path d="M12 5v14"/><path d="M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
  overview: '<path d="M4 9V4h5"/><path d="M20 9V4h-5"/><path d="M4 15v5h5"/><path d="M20 15v5h-5"/>',
  locate: '<path d="M12 3l7 18-7-4-7 4z"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3"/>',
  'mic-off': '<path d="M15 10V6a3 3 0 0 0-5.7-1.3"/><path d="M9 9v2a3 3 0 0 0 4.9 2.3"/><path d="M5 11a7 7 0 0 0 11.8 5.1"/><path d="M19 11a7 7 0 0 1-.5 2.6"/><path d="M12 18v3"/><path d="M3.5 3.5l17 17"/>',
  voice: '<path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z"/><path d="M15.5 9a4 4 0 0 1 0 6"/><path d="M18.5 6.5a7.5 7.5 0 0 1 0 11"/>',
  'voice-off': '<path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z"/><path d="M16 9.5l5 5"/><path d="M21 9.5l-5 5"/>',
  settings: '<path d="M4 7h9"/><path d="M19 7h1"/><circle cx="16" cy="7" r="2.5"/><path d="M4 17h2"/><path d="M12 17h8"/><circle cx="9" cy="17" r="2.5"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>',
  close: '<path d="M6 6l12 12"/><path d="M18 6L6 18"/>',
  pin: '<path d="M12 21s-6.5-5.8-6.5-11a6.5 6.5 0 0 1 13 0c0 5.2-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>',
  end: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
};

export function icon(name, cls = '') {
  return `<svg class="ic ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${P[name] ?? P.straight}</svg>`;
}

export const has = (name) => name in P;
