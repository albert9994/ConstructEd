/* Scenele camerelor și obiectele din ele, desenate în SVG local (merg fără internet).
   Toate culorile sunt în desen; textul din scenă vine din date și trece prin esc() în play.js. */
"use strict";

const SLOTS = [[23, 29], [73, 27], [26, 73], [74, 73]]; // centrul fiecărui obiect, în % din scenă
const CHEST_SLOT = 3;

const DEFAULT_PROP = { boarding_pass: "pass", voucher: "voucher", tag: "suitcase", email: "email", message: "message", policy: "dossier", note: "postit", board: "board", log: "log" };

/* ---------- obiecte (64 x 52) ---------- */
const r = (x, y, w, h, fill, rx = 2, extra = "") => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" ${extra}/>`;
const line = (d, stroke, width = 2) => `<path d="${d}" stroke="${stroke}" stroke-width="${width}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`;
const dot = (cx, cy, radius, fill) => `<circle cx="${cx}" cy="${cy}" r="${radius}" fill="${fill}"/>`;

const PROP_ART = {
  board: r(3, 6, 58, 40, "#0b0f17", 4) + r(3, 6, 58, 9, "#27406e", 4) + line("M9 22h20M36 22h18M9 30h24M40 30h12M9 38h18M34 38h20", "#ffc14d", 3),
  pass: r(3, 12, 58, 30, "#f6ecd3", 3) + r(3, 12, 58, 9, "#2355a6", 3) + line("M45 22v19", "#a8946a", 1.5) + line("M9 28h16M9 35h26", "#4a3f28", 2.5) + line("M50 27v10M54 27v10", "#2a2316", 2),
  suitcase: line("M24 14V8h16v6", "#3b2a1a", 3.5) + r(9, 14, 46, 32, "#8a5a32", 6) + line("M20 15v30M44 15v30", "#6c4424", 3) + r(36, 22, 13, 9, "#f6ecd3", 2) + line("M36 24l-6-4", "#f6ecd3", 1.5),
  keys: r(4, 5, 56, 42, "#6d4a2b", 4) + line("M14 13h.1M32 13h.1M50 13h.1", "#e8c275", 5) + line("M14 16v6M32 16v6", "#cfd6e4", 2) + dot(14, 27, 5, "none") + line("M14 22a5 5 0 1 0 .1 0M14 32v10M14 38h5M32 22a5 5 0 1 0 .1 0M32 32v10M32 38h5", "#e8c275", 2.5),
  voucher: r(5, 9, 54, 36, "#f3e3bb", 4) + r(9, 13, 46, 28, "none", 2, 'stroke="#a8864a" stroke-width="1.5"') + line("M15 20h24M15 27h34M15 34h18", "#5a4520", 2.5) + dot(47, 34, 5, "#b23a3a"),
  register: r(6, 6, 52, 34, "#2b3244", 4) + r(10, 10, 44, 26, "#bfe0ff", 2) + line("M15 17h22M15 23h32M15 29h16", "#1d3557", 2.5) + line("M26 41l-3 7h18l-3-7", "#8b94a9", 3),
  shelf: line("M4 25h56M4 47h56", "#b98a55", 4) + r(8, 9, 15, 14, "#3d465c") + r(27, 6, 13, 17, "#242a38") + r(45, 12, 12, 11, "#59627a") + r(12, 31, 18, 14, "#242a38") + r(36, 33, 20, 12, "#3d465c") + r(29, 14, 7, 5, "#f6ecd3", 1) + r(18, 35, 7, 5, "#f6ecd3", 1),
  ticket: r(8, 12, 48, 29, "#f4dfa0", 4) + r(8, 24, 48, 8, "#c2275a", 0) + line("M14 18h18M14 37h26", "#3c2f10", 2.5) + dot(48, 18, 3.5, "#1d3f9a"),
  phone: r(10, 24, 44, 23, "#3a4256", 5) + line("M13 17c6-12 32-12 38 0l-7 7-6-4v-5c-4-1-8-1-12 0v5l-6 4z", "#cfd6e4", 3) + dot(24, 34, 2.5, "#cfd6e4") + dot(32, 34, 2.5, "#cfd6e4") + dot(40, 34, 2.5, "#cfd6e4") + dot(24, 41, 2.5, "#cfd6e4") + dot(32, 41, 2.5, "#cfd6e4") + dot(40, 41, 2.5, "#cfd6e4"),
  email: r(4, 6, 56, 40, "#1b2431", 4) + r(10, 13, 40, 26, "#eef3fa", 3) + line("M11 15l19 14 19-14", "#2f6fd0", 2.5) + dot(52, 13, 7, "#e2334f") + line("M52 10v4M52 17h.1", "#fff", 2),
  postit: r(13, 6, 38, 40, "#f8df6a", 1, 'transform="rotate(-4 32 26)"') + line("M20 18h23M20 26h23M20 34h14", "#6b5310", 2.5) + r(26, 3, 13, 7, "#e9e4cf", 1, 'opacity=".85"'),
  alerts: r(4, 7, 56, 39, "#141b26", 4) + dot(14, 17, 4.5, "#ff4d67") + line("M23 17h29M12 28h40M12 37h26", "#7fd9e4", 2.5),
  message: line("M8 9h34a4 4 0 0 1 4 4v14a4 4 0 0 1-4 4H20l-9 8v-8H8a4 4 0 0 1-4-4V13a4 4 0 0 1 4-4z", "#e7edf3", 2.5) + line("M12 17h24M12 23h16", "#e7edf3", 2.5) + dot(50, 33, 11, "#e2334f") + line("M50 27v7M50 39h.1", "#fff", 3),
  dossier: line("M5 14h18l5 6h31v26H5z", "#8c6a34", 2) + r(6, 21, 52, 25, "#d9a94f", 2) + r(17, 27, 30, 10, "#f6ecd3", 1) + line("M21 32h22", "#8c2f2f", 3),
  history: r(14, 4, 37, 45, "#eef1f6", 3) + line("M20 14h.1M20 24h.1M20 34h.1", "#2f6fd0", 4) + line("M27 14h17M27 24h17M27 34h12M20 42h24", "#3d4a60", 2.5),
  dashboard: r(4, 6, 56, 40, "#111927", 4) + r(11, 28, 8, 12, "#3fd2e3", 1) + r(23, 21, 8, 19, "#3fd2e3", 1) + r(35, 31, 8, 9, "#3fd2e3", 1) + r(47, 14, 8, 26, "#ff4d67", 1) + line("M10 14h24", "#94a2b2", 2.5),
  log: r(13, 3, 38, 46, "#252e3d", 3) + line("M19 11h18M19 21h18M19 31h18M19 41h18", "#5b6880", 4) + line("M43 11h.1M43 31h.1M43 41h.1", "#5fd6a4", 4) + line("M43 21h.1", "#ff4d67", 5),
  memo: r(13, 3, 38, 46, "#fbfaf4", 2) + line("M19 13h26M19 20h26M19 27h18", "#3d4a60", 2.5) + dot(38, 38, 7, "none") + line("M38 31a7 7 0 1 0 .1 0M34 38l3 3 5-6", "#b5142f", 2),
};

/* ---------- cufere: [închis, deschis] ---------- */
const glow = dot(32, 28, 24, "#ffd35a").replace("/>", ' opacity=".28"/>');
const CHEST_ART = {
  briefcase: [
    line("M24 15V9h16v6", "#2a1c10", 3.5) + r(6, 15, 52, 31, "#5d3a1e", 5) + line("M6 27h52", "#3b2411", 2) + r(23, 23, 18, 10, "#e2b657", 2) + line("M27 28h.1M32 28h.1M37 28h.1", "#2a1c10", 3),
    glow + line("M25 5V1h14v4", "#2a1c10", 2.5) + `<path d="M13 5h38l7 21H6z" fill="#7a4f2a"/><path d="M16 9h32l4.5 15h-41z" fill="#3b2411"/>`
      + r(20, 14, 24, 18, "#fbfaf4", 2) + line("M25 19h14M25 23h10", "#3d4a60", 2) + r(6, 27, 52, 20, "#5d3a1e", 5) + r(6, 25, 52, 4, "#ffe29a", 2) + r(23, 34, 18, 6, "#e2b657", 2),
  ],
  safe: [
    r(9, 4, 46, 43, "#59637a", 5) + r(14, 9, 36, 33, "#6f7a93", 3) + dot(29, 25, 9, "#cdd4e3") + line("M29 19v6l4 3", "#2b3244", 2.5) + line("M44 20v12", "#cdd4e3", 3) + line("M15 49h6M43 49h6", "#3d465c", 3),
    glow + r(9, 4, 46, 43, "#59637a", 5) + r(14, 9, 36, 33, "#141925", 2) + r(20, 27, 22, 14, "#fbfaf4", 2) + line("M24 32h14M24 36h9", "#3d4a60", 2) + line("M50 7l12 6v31l-12-2z", "#8b95ae", 3),
  ],
  locker: [
    r(10, 3, 44, 46, "#47607f", 3) + line("M32 4v44", "#2c3f58", 2.5) + line("M16 11h10M16 16h10M38 11h10M38 16h10", "#2c3f58", 2) + r(25, 24, 14, 11, "#e2b657", 2) + line("M28 24v-3a4 4 0 0 1 8 0v3", "#e2b657", 2.5),
    glow + r(10, 3, 44, 46, "#47607f", 3) + r(14, 7, 36, 38, "#141d2b", 1) + line("M14 28h36", "#47607f", 3) + r(21, 30, 16, 12, "#fbfaf4", 2) + line("M25 34h8M25 38h6", "#3d4a60", 2) + line("M50 5l11 5v38l-11-3z", "#6783a8", 3),
  ],
  terminal: [
    r(5, 5, 54, 37, "#0c1118", 4, 'stroke="#3fd2e3" stroke-width="1.5"') + line("M13 16l6 5-6 5M23 28h10", "#3fd2e3", 2.5) + r(38, 20, 13, 11, "#ff4d67", 2) + line("M41 20v-3a3.5 3.5 0 0 1 7 0v3", "#ff4d67", 2) + line("M22 48h20M32 43v5", "#7b879a", 3),
    glow + r(5, 5, 54, 37, "#0c1118", 4, 'stroke="#5fd6a4" stroke-width="2"') + line("M13 14h26M13 21h34M13 28h20", "#5fd6a4", 2.5) + line("M44 29l4 4 7-8", "#5fd6a4", 3) + line("M22 48h20M32 43v5", "#7b879a", 3),
  ],
  dossier: [
    line("M5 12h18l5 6h31v30H5z", "#7d5f2d", 2) + r(6, 18, 52, 29, "#c9973f", 2) + line("M6 31h52", "#7d1f2b", 5) + r(25, 25, 14, 12, "#dfe4ee", 3) + line("M28 25v-3a4 4 0 0 1 8 0v3", "#dfe4ee", 2.5),
    glow + r(8, 6, 44, 30, "#fbfaf4", 2) + line("M14 13h30M14 19h30M14 25h18", "#3d4a60", 2.5) + r(6, 29, 52, 18, "#c9973f", 2) + line("M14 38h20", "#7d5f2d", 3),
  ],
  channel: [
    r(7, 8, 50, 36, "#1a1016", 5, 'stroke="#ff4d67" stroke-width="1.5"') + line("M20 30a12 12 0 0 1 24 0", "#ff4d67", 2.5) + dot(32, 30, 4, "#ff4d67") + line("M13 17a22 22 0 0 1 10-7M51 17a22 22 0 0 0-10-7", "#7b879a", 2),
    glow + r(7, 8, 50, 36, "#0f1c17", 5, 'stroke="#5fd6a4" stroke-width="2"') + line("M20 30a12 12 0 0 1 24 0M14 24a20 20 0 0 1 36 0", "#5fd6a4", 2.5) + dot(32, 30, 4, "#5fd6a4"),
  ],
};

const propArt = (name) => `<svg class="art" viewBox="0 0 64 52" aria-hidden="true">${PROP_ART[name] || PROP_ART.memo}</svg>`;
const chestArt = (kind, open) => `<svg class="art" viewBox="0 0 64 52" aria-hidden="true">${(CHEST_ART[kind] || CHEST_ART.safe)[open ? 1 : 0]}</svg>`;

/* ---------- decoruri (400 x 300): perete sus, tejghea / masă jos ---------- */
const wall = (color) => r(0, 0, 400, 176, color, 0);
const floor = (color, edge) => r(0, 176, 400, 124, color, 0) + r(0, 176, 400, 7, edge, 0);

const SCENE_ART = {
  "": () => wall("#222c47") + floor("#2c2f42", "#474b66") + r(150, 26, 100, 126, "#1a2238", 6) + dot(232, 92, 5, "#e2b657") + line("M0 60h150M250 60h150", "#2b3756", 3),
  airport: () => wall("#1c2c4d") + floor("#3a3f52", "#8b93aa")
    + r(122, 14, 156, 112, "#6f9fd8", 6) + r(122, 88, 156, 38, "#44506e", 0) + line("M174 14v112M226 14v112", "#1c2c4d", 4)
    + line("M150 68l60-8 14-18h8l-7 19 30-3 7-9h6l-5 16-95 14z", "#eef3fb", 3)
    + r(132, 140, 136, 22, "#f2b705", 3) + `<text x="200" y="155" text-anchor="middle" font-size="12" font-weight="700" fill="#231a00">GATES A1 – C24</text>`
    + line("M20 236h360", "#4a5168", 2) + line("M0 262l400 0", "#4a5168", 2),
  hotel: () => wall("#3a2233") + floor("#4a3120", "#c79a55")
    + line("M40 0v176M80 0v176M320 0v176M360 0v176", "#47293f", 8)
    + r(142, 20, 116, 30, "#1f1420", 4) + `<text x="200" y="40" text-anchor="middle" font-size="13" font-weight="700" letter-spacing="2" fill="#e8c275">RECEPTION</text>`
    + line("M200 62v26", "#c79a55", 3) + line("M176 108l10-20h28l10 20z", "#f4d58a", 2) + dot(200, 112, 26, "#f4d58a").replace("/>", ' opacity=".16"/>')
    + r(150, 196, 100, 104, "#3a2517", 4) + line("M186 168a14 12 0 0 1 28 0zM200 156v-6", "#e8c275", 3),
  lostproperty: () => wall("#27303b") + floor("#3b342b", "#8a7b62")
    + line("M126 50h148M126 98h148M126 146h148M130 22v150M270 22v150", "#6d5c45", 5)
    + r(140, 26, 30, 22, "#4a566b") + r(178, 32, 24, 16, "#70513a") + r(216, 24, 40, 24, "#2f3848")
    + r(146, 72, 44, 24, "#70513a") + r(198, 78, 26, 18, "#4a566b") + r(232, 70, 28, 26, "#3a4356")
    + r(138, 120, 32, 24, "#2f3848") + r(182, 126, 48, 18, "#4a566b") + r(238, 118, 24, 26, "#70513a")
    + r(146, 5, 108, 16, "#d8cdb4", 2) + `<text x="200" y="16" text-anchor="middle" font-size="9" font-weight="700" fill="#2b2418">LOST PROPERTY</text>`,
  soc: () => wall("#0b111b") + floor("#161c27", "#2e8d99")
    + r(132, 18, 136, 86, "#0f2a33", 5) + line("M140 82l22-20 18 10 24-32 20 22 34-30", "#3fd2e3", 2.5) + line("M142 30h40M142 38h26", "#5b8b96", 2)
    + r(140, 114, 26, 58, "#1d2533") + r(172, 114, 26, 58, "#1d2533") + r(204, 114, 26, 58, "#1d2533") + r(236, 114, 26, 58, "#1d2533")
    + line("M147 124h12M147 136h12M179 130h12M211 124h12M211 148h12M243 136h12", "#5fd6a4", 3) + line("M179 154h12M243 160h12", "#ff4d67", 3)
    + line("M0 214h400M0 258h400", "#202a3a", 2),
  client: () => wall("#1c232f") + floor("#33281f", "#9c7c55")
    + r(128, 16, 144, 118, "#3f5878", 4) + r(140, 74, 22, 60, "#202b3d") + r(166, 52, 28, 82, "#26344a") + r(198, 86, 22, 48, "#1c2637") + r(224, 62, 34, 72, "#222e43")
    + line("M146 84h8M146 98h8M174 64h10M174 78h10M232 74h16M232 90h16", "#f3c265", 3) + line("M200 16v118M128 74h144", "#1c232f", 4)
    + dot(200, 156, 13, "#e7edf3") + line("M200 148v8l6 4", "#1c232f", 2.5) + line("M0 232h400", "#3f3127", 2),
  boardroom: () => wall("#181c27") + floor("#1f2430", "#3fd2e3")
    + r(118, 14, 164, 104, "#0d1c2b", 6, 'stroke="#3d4a60" stroke-width="3"') + line("M136 96V70M160 96V54M184 96V78M208 96V42M232 96V62M256 96V36", "#3fd2e3", 10) + line("M134 30h70", "#7b879a", 3)
    + line("M60 300c10-90 60-124 140-124s130 34 140 124z", "#4a3426", 3) + `<path d="M62 300c10-88 60-112 138-112s128 24 138 112z" fill="#3a2a1f"/>`
    + r(176, 134, 48, 38, "#2b3242", 12),
  gallery: () => wall("#2b1f2c") + floor("#3f2e22", "#b08a55")
    + r(14, 0, 22, 176, "#d8cdb4", 0) + r(364, 0, 22, 176, "#d8cdb4", 0) + line("M20 6v164M30 6v164M370 6v164M380 6v164", "#b3a68a", 2)
    + r(132, 14, 58, 70, "#c9973f", 3) + r(138, 20, 46, 58, "#33506b", 1) + r(210, 14, 58, 70, "#c9973f", 3) + r(216, 20, 46, 58, "#5b3a33", 1)
    + line("M146 66l12-20 8 10 10-14", "#9fc0dd", 2.5) + dot(239, 40, 9, "#e6c9a8") + line("M224 72c2-18 28-18 30 0", "#e6c9a8", 5)
    + r(160, 176, 80, 74, "#1b1420", 3) + r(156, 112, 88, 66, "rgba(190,225,255,.14)", 4, 'stroke="#cfe6ff" stroke-width="2"')
    + line("M172 126l20 36M188 120l12 22", "#eaf5ff", 1.5) + `<text x="200" y="196" text-anchor="middle" font-size="10" font-weight="700" fill="#e8c275">CASE 17</text>`
    + line("M128 214c30 14 114 14 144 0", "#9a2740", 4) + line("M128 214v44M272 214v44", "#e2b657", 4),
  archive: () => wall("#20261f") + floor("#2f2418", "#8a6a43")
    + [22, 66, 110].map((y) => line(`M124 ${y + 34}h152`, "#6d5236", 5)
      + [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((i) => r(130 + i * 14, y + (i % 3) * 3, 11, 32 - (i % 3) * 3, ["#7a3b35", "#3f5878", "#8a7b4a", "#47604a"][(i + y) % 4], 1)).join("")).join("")
    + r(122, 6, 156, 150, "none", 4, 'stroke="#6d5236" stroke-width="5"')
    + dot(200, 188, 40, "#ffd98a").replace("/>", ' opacity=".18"/>') + line("M200 214v-26M188 214h24", "#e2b657", 3) + `<path d="M182 188c4-18 32-18 36 0z" fill="#2f7a55"/>`
    + r(118, 216, 164, 16, "#5a4129", 3) + line("M132 232v60M268 232v60", "#5a4129", 7) + r(150, 208, 30, 8, "#fbfaf4", 1) + r(222, 209, 34, 7, "#e9dfc4", 1),
  study: () => wall("#1d2a3a") + floor("#3b2b22", "#a98154")
    + r(130, 14, 140, 112, "#0c1830", 8, 'stroke="#8b6b45" stroke-width="5"') + dot(246, 36, 9, "#f4e9b8")
    + r(138, 84, 18, 40, "#1d3050", 0) + r(160, 66, 16, 58, "#24395c", 0) + r(182, 92, 30, 32, "#1d3050", 0) + r(226, 58, 14, 66, "#24395c", 0) + r(244, 88, 20, 36, "#1d3050", 0)
    + line("M233 46v12", "#24395c", 4) + dot(233, 72, 5, "#f4e9b8") + line("M233 69v3h3", "#24395c", 1.2) + line("M142 94h4M166 78h4M192 104h4M250 100h4M200 112h4", "#f3c265", 3)
    + line("M200 17v106M133 70h134", "#8b6b45", 2.5) + r(120, 190, 160, 18, "#6a4a30", 3) + r(132, 208, 136, 70, "#543a26", 3)
    + line("M168 232h64M168 252h64", "#e2b657", 3) + r(176, 180, 48, 10, "#fbfaf4", 1) + line("M232 188l14-18", "#e2b657", 2.5),
};

const sceneArt = (key) => `<svg class="backdrop" viewBox="0 0 400 300" preserveAspectRatio="none" aria-hidden="true">${(SCENE_ART[key] || SCENE_ART[""])()}</svg>`;
