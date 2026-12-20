const drawings = {
  file: '<path d="M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h5"/>',
  folder: '<path d="M2 7V5a2 2 0 0 1 2-2h5l3 3h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7ZM2 9h20"/>',
  shield: '<path d="M12 2 3.5 5.5V11c0 5 3.5 8.3 8.5 11 5-2.7 8.5-6 8.5-11V5.5zM8 12l3 3 5-6"/>',
  drive: '<path d="M2 14l3-10h14l3 10M2 14h20v6H2zM6 17h.1m3 0h.1"/>',
  logout: '<path d="M10 4H4v16h6M9 12h12m-5-5 5 5-5 5"/>',
  tv: '<rect x="2" y="6" width="20" height="15" rx="3"/><path d="m8 2 4 4 4-4m-6 9 5 2.5-5 2.5z"/>',
  home: '<path d="m3 10 9-8 9 8v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
  photo: '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/>',
  album: '<rect x="3" y="6" width="18" height="15" rx="3"/><path d="M6 3h12M3 18l5-5 4 4 3-3 6 5"/><circle cx="15.5" cy="10.5" r="1"/>',
  movie: '<rect x="2" y="6" width="14" height="13" rx="2.5"/><path d="m16 10 5-3a.65.65 0 0 1 1 .6v9.8a.65.65 0 0 1-1 .6l-5-3Z"/>',
  heart: '<path d="M20.5 5.7a5.5 5.5 0 0 0-8.5.8 5.5 5.5 0 0 0-8.5-.8C-.7 10 4 16 12 21 20 16 24.7 10 20.5 5.7Z"/>',
  search: '<circle cx="10.7" cy="10.7" r="7.3"/><path d="m16 16 5 5"/>',
  upload: '<path d="M6.5 18H6a5 5 0 0 1-1-9.9A7 7 0 0 1 18.4 9 4.5 4.5 0 0 1 18 18h-.5M12 21V11m-4 4 4-4 4 4"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  prev: '<path d="m15 6-6 6 6 6"/>',
  next: '<path d="m9 6 6 6-6 6"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  list: '<path d="M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1"/>',
  sort: '<path d="M3 5h12M3 10h8M3 15h5M17 9v11m-4-4 4 4 4-4"/>',
  more: '<g fill="currentColor" stroke="none"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></g>',
  play: '<path fill="currentColor" d="M7 4.5v15a1 1 0 0 0 1.5.8l12-7.4a1 1 0 0 0 0-1.8l-12-7.4a1 1 0 0 0-1.5.8Z"/>',
  close: '<path d="M6 6l12 12M6 18 18 6"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4"/>',
  edit: '<path d="m14 5 3-3 5 5-3 3M14 5 3 16l-1 6 6-1 11-11z"/>',
  trash: '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.2"/>',
};
export function icon(name) {
  return '<svg aria-hidden="true" class="icon i-' + name +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">' +
    drawings[name] + '</svg>';
}
