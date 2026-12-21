/* Shared script for the QR Attendance mockups.
   1. Copies each <template> into every frame that names it with data-tpl, so the desktop and
      mobile views use the same markup and only the CSS decides the layout.
   2. Draws placeholder QR codes. They have the finder, timing and alignment patterns of a
      version 2 code with seeded random data, so they look right but do not scan. */

const ICONS = {
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  pencil: '<path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/>',
  diamond: '<path d="M12 3.5l8.5 8.5-8.5 8.5L3.5 12z"/>',
  pin: '<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
  cross: '<path d="M6 6l12 12M18 6L6 18"/>',
  return: '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
  qr: '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2v2h-2zM18 18h2v2h-2zM18 14h2M14 19.5h2"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  calendar: '<rect x="3.5" y="5" width="17" height="15.5" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
  archive: '<rect x="3" y="4" width="18" height="5" rx="1.5"/><path d="M5 9v9a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V9M10 13h4"/>',
  left: '<path d="M15 5l-7 7 7 7"/>',
  right: '<path d="M9 5l7 7-7 7"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  download: '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
  expand: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  list: '<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.01"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6 6 0 0 1 3.5 6"/>',
  dots: '<path d="M6 12h.01M12 12h.01M18 12h.01"/>',
  camera: '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
  retry: '<path d="M20 12a8 8 0 1 1-2.3-5.6"/><path d="M20 4v5h-5"/>',
  desktop: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
  phone: '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
};

function addIconSprite() {
  const symbols = Object.entries(ICONS)
    .map(([name, body]) => '<symbol id="i-' + name + '" viewBox="0 0 24 24">' + body + '</symbol>')
    .join('');
  document.body.insertAdjacentHTML('afterbegin',
    '<svg width="0" height="0" style="position:absolute" aria-hidden="true">' + symbols + '</svg>');
}

function fillTemplates() {
  let el;
  while ((el = document.querySelector('[data-tpl]:not([data-filled])'))) {
    el.dataset.filled = '1';
    el.append(document.getElementById(el.dataset.tpl).content.cloneNode(true));
  }
}

function rng(a) {
  return function () {
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

function qrSvg(seed) {
  const n = 25, m = [...Array(n)].map(() => Array(n).fill(null)), r = rng(seed);
  const finder = (y, x) => {
    for (let i = -1; i <= 7; i++) for (let j = -1; j <= 7; j++) {
      const a = y + i, b = x + j;
      if (a < 0 || b < 0 || a >= n || b >= n) continue;
      const d = Math.max(Math.abs(i - 3), Math.abs(j - 3));
      m[a][b] = i >= 0 && i <= 6 && j >= 0 && j <= 6 && (d === 3 || d <= 1);
    }
  };
  finder(0, 0); finder(0, n - 7); finder(n - 7, 0);
  for (let i = 8; i < n - 8; i++) { m[6][i] = i % 2 === 0; m[i][6] = i % 2 === 0; }
  for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) m[18 + i][18 + j] = Math.max(Math.abs(i), Math.abs(j)) !== 1;
  m[n - 8][8] = true;
  let d = '';
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    if (m[y][x] === null) m[y][x] = r() > 0.52;
    if (m[y][x]) d += 'M' + x + ' ' + y + 'h1v1h-1z';
  }
  return '<svg viewBox="-4 -4 33 33" shape-rendering="crispEdges" aria-hidden="true">' +
    '<rect x="-4" y="-4" width="33" height="33" fill="#fff"/><path d="' + d + '" fill="#000"/></svg>';
}

addIconSprite();
fillTemplates();
document.querySelectorAll('[data-qr]').forEach((el) => { el.innerHTML = qrSvg(Number(el.dataset.qr)); });
