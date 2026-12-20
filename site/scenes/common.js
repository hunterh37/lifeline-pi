// Shared drawing kit for the two demo videos. Brand: EchoStep direction 04 "Steady"
// (docs/EchoStep-Brand-Styles.pdf, ios/Lifeline/Views/Brand.swift).
// Seizure-safe by design: nothing flashes or strobes; every change eases in over >= 300 ms,
// urgency is steady amber plus words, never red.
//
// Each scene exposes window.renderFrame(t) (a pure function of time in seconds) and window.DURATION,
// so scripts/record.mjs can step it frame by frame. Open a scene with ?play to watch it live.

export const W = 1920, H = 1080, FPS = 30;

export const C = {
  indigo: '#2B2D5C', purple: '#7A66C7', lilac: '#A99BE6', amber: '#E8A317', amberInk: '#8A5A00',
  teal: '#2E8C80', tealLight: '#3FB3A4', haze: '#F3F2F9', muted: '#6E6F8F', rule: '#DCDAEB',
  night: '#23244A', deep: '#1B1C3A', deeper: '#141530', nightText: '#C9C7E3', white: '#FFFFFF',
};

export const FONT = '"Gill Sans", "Gill Sans MT", "Gill Sans Nova", Seravek, Calibri, sans-serif';

// ---------- timing ----------
export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a, b, u) => a + (b - a) * u;
export const smooth = (u) => { u = clamp(u); return u * u * (3 - 2 * u); };
export const ease = (u) => { u = clamp(u); return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; };
export const easeOut = (u) => 1 - Math.pow(1 - clamp(u), 3);
/** 0 before a, eased 0..1 over [a, b], 1 after. */
export const seg = (t, a, b, f = ease) => f((t - a) / (b - a));
/** Fade in over [a, a+fi], hold, fade out over [b-fo, b]. */
export const window_ = (t, a, b, fi = 0.5, fo = 0.5) => Math.min(seg(t, a, a + fi), 1 - seg(t, b - fo, b));

export function rng(seed) {
  let s = seed >>> 0;
  return () => { s = (s + 0x6D2B79F5) >>> 0; let x = s; x = Math.imul(x ^ (x >>> 15), x | 1); x ^= x + Math.imul(x ^ (x >>> 7), x | 61); return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
}

export function hexA(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

// ---------- canvas ----------
export function setup() {
  const cv = document.getElementById('c');
  cv.width = W; cv.height = H;
  const ctx = cv.getContext('2d');
  return ctx;
}

export function text(ctx, s, x, y, o = {}) {
  const { size = 28, weight = 400, color = C.white, align = 'left', alpha = 1, track = 0, caps = false, base = 'alphabetic', maxW } = o;
  if (alpha <= 0.001) return 0;
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.font = `${weight} ${size}px ${FONT}`;
  ctx.fillStyle = color;
  ctx.textAlign = align;
  ctx.textBaseline = base;
  ctx.letterSpacing = `${track}px`;
  const str = caps ? s.toUpperCase() : s;
  ctx.fillText(str, x, y, maxW);
  const w = ctx.measureText(str).width;
  ctx.restore();
  return w;
}

/** Tracked caps label, like BrandLabel in the app. */
export const label = (ctx, s, x, y, o = {}) => text(ctx, s, x, y, { size: 16, weight: 600, track: 3, caps: true, color: C.nightText, ...o });

export function rrect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
}

export function wavePoints(cx, cy, r) {
  const pts = [];
  for (let i = 0; i <= 60; i++) {
    const t = i / 60;
    const y = 0.46 * Math.exp(-3 * t) * Math.sin(2 * Math.PI * 2 * t);
    pts.push([cx + (-0.64 + 1.04 * t) * r, cy - y * r]);
  }
  return pts;
}

/** The EchoStep mark: indigo rounded square, white settle wave, teal rest dot. */
export function mark(ctx, cx, cy, size, { reverse = false, alpha = 1, draw = 1 } = {}) {
  const r = size / 2;
  ctx.save();
  ctx.globalAlpha *= alpha;
  rrect(ctx, cx - r, cy - r, size, size, r * 0.5);
  ctx.fillStyle = reverse ? C.white : C.indigo; ctx.fill();
  const pts = wavePoints(cx, cy, r);
  const n = Math.max(2, Math.round(pts.length * clamp(draw)));
  ctx.beginPath();
  pts.slice(0, n).forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.strokeStyle = reverse ? C.indigo : C.white;
  ctx.lineWidth = r * 0.12; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.stroke();
  const d = seg(draw, 0.85, 1);
  if (d > 0) {
    ctx.beginPath(); ctx.arc(cx + 0.58 * r, cy, r * 0.12 * d, 0, Math.PI * 2);
    ctx.fillStyle = C.teal; ctx.fill();
  }
  ctx.restore();
}

export function lockup(ctx, x, y, size = 44, o = {}) {
  mark(ctx, x + size / 2, y, size, o);
  text(ctx, 'EchoStep', x + size + 16, y + size * 0.3, { size: size * 0.82, weight: 600, track: 1, color: o.ink || C.white, alpha: o.alpha ?? 1 });
}

/** Night-indigo stage with a soft purple glow; the same for every frame (no flicker). */
export function stage(ctx) {
  ctx.fillStyle = C.deep; ctx.fillRect(0, 0, W, H);
  const g = ctx.createRadialGradient(W * 0.3, H * 0.15, 0, W * 0.3, H * 0.15, W * 0.8);
  g.addColorStop(0, hexA(C.purple, 0.16)); g.addColorStop(1, hexA(C.purple, 0));
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  const g2 = ctx.createRadialGradient(W * 0.85, H * 1.0, 0, W * 0.85, H, W * 0.6);
  g2.addColorStop(0, hexA(C.teal, 0.10)); g2.addColorStop(1, hexA(C.teal, 0));
  ctx.fillStyle = g2; ctx.fillRect(0, 0, W, H);
}

/** iPhone frame; draws `screen(ctx, w, h)` clipped to the display, origin at its top-left. */
export function phone(ctx, x, y, w, h, screen, { dx = 0 } = {}) {
  x += dx;
  ctx.save();
  ctx.shadowColor = 'rgba(0,0,0,0.45)'; ctx.shadowBlur = 60; ctx.shadowOffsetY = 24;
  rrect(ctx, x, y, w, h, 64); ctx.fillStyle = '#0D0E22'; ctx.fill();
  ctx.restore();
  rrect(ctx, x, y, w, h, 64); ctx.strokeStyle = '#3A3C6B'; ctx.lineWidth = 2; ctx.stroke();
  const b = 14, sx = x + b, sy = y + b, sw = w - 2 * b, sh = h - 2 * b;
  ctx.save();
  rrect(ctx, sx, sy, sw, sh, 52); ctx.clip();
  ctx.translate(sx, sy);
  screen(ctx, sw, sh);
  ctx.restore();
  rrect(ctx, x + w / 2 - 62, y + b + 12, 124, 36, 18); ctx.fillStyle = '#000'; ctx.fill();
}

/** iOS-ish status bar on a light screen. */
export function statusBar(ctx, w, color = C.indigo) {
  text(ctx, '9:41', 52, 46, { size: 20, weight: 600, color });
  ctx.fillStyle = color;
  for (let i = 0; i < 4; i++) { rrect(ctx, w - 118 + i * 8, 40 - i * 3, 5, 6 + i * 3, 1.5); ctx.fill(); }
  rrect(ctx, w - 74, 30, 36, 17, 5); ctx.strokeStyle = color; ctx.lineWidth = 1.5; ctx.stroke();
  rrect(ctx, w - 71, 33, 26, 11, 3); ctx.fill();
}

/** Bottom tab bar with the app's four tabs. */
export function tabBar(ctx, w, h, active) {
  ctx.fillStyle = 'rgba(255,255,255,0.94)'; ctx.fillRect(0, h - 96, w, 96);
  ctx.fillStyle = C.rule; ctx.fillRect(0, h - 96, w, 1);
  const tabs = ['Alerts', 'Map', 'Devices', 'Settings'];
  tabs.forEach((t, i) => {
    const cx = (w / 4) * (i + 0.5), on = t === active;
    ctx.beginPath(); ctx.arc(cx, h - 66, 9, 0, Math.PI * 2);
    ctx.fillStyle = on ? C.purple : '#B8B6CF'; ctx.fill();
    text(ctx, t, cx, h - 36, { size: 15, weight: on ? 600 : 400, color: on ? C.purple : C.muted, align: 'center' });
  });
  rrect(ctx, w / 2 - 70, h - 14, 140, 5, 3); ctx.fillStyle = C.indigo; ctx.fill();
}

/** Caption block at top-left: tracked label + headline + sub, crossfading between beats. */
export function caption(ctx, beats, t, x = 96, y = 120) {
  for (const b of beats) {
    const a = window_(t, b.a, b.b, 0.6, 0.6);
    if (a <= 0) continue;
    const rise = (1 - seg(t, b.a, b.a + 0.8, easeOut)) * 14;
    label(ctx, b.label, x, y + rise, { alpha: a, color: b.color || C.lilac });
    text(ctx, b.title, x, y + 62 + rise, { size: 54, weight: 600, alpha: a, color: C.white });
    if (b.sub) text(ctx, b.sub, x, y + 108 + rise, { size: 26, alpha: a * 0.9, color: C.nightText });
  }
}

/** Beat progress strip along the bottom. */
export function progress(ctx, steps, t, { x = 96, y = H - 70, w = W - 192, alpha = 1 } = {}) {
  if (alpha <= 0) return;
  ctx.save(); ctx.globalAlpha = alpha;
  const n = steps.length, gap = 14, sw = (w - gap * (n - 1)) / n;
  steps.forEach((s, i) => {
    const sx = x + i * (sw + gap);
    const p = clamp((t - s.a) / (s.b - s.a));
    rrect(ctx, sx, y, sw, 4, 2); ctx.fillStyle = 'rgba(201,199,227,0.18)'; ctx.fill();
    if (p > 0) { rrect(ctx, sx, y, sw * p, 4, 2); ctx.fillStyle = s.color || C.lilac; ctx.fill(); }
    const on = t >= s.a;
    label(ctx, `${String(i + 1).padStart(2, '0')}  ${s.name}`, sx, y + 34, { size: 14, color: on ? C.white : 'rgba(201,199,227,0.5)' });
  });
  ctx.restore();
}

/** Title / end card: centred mark + lines, on a dim scrim. */
export function card(ctx, a, { kicker, title, sub, draw = 1 }) {
  if (a <= 0) return;
  ctx.save();
  ctx.globalAlpha = a;
  ctx.fillStyle = hexA(C.deep, 0.92); ctx.fillRect(0, 0, W, H);
  mark(ctx, W / 2, H / 2 - 150, 120, { draw });
  if (kicker) label(ctx, kicker, W / 2, H / 2 - 30, { align: 'center', size: 18, track: 5, color: C.lilac });
  text(ctx, title, W / 2, H / 2 + 52, { size: 76, weight: 600, align: 'center' });
  if (sub) text(ctx, sub, W / 2, H / 2 + 116, { size: 32, align: 'center', color: C.nightText });
  ctx.restore();
}

/** Two slow ripples = the shoe's double buzz, drawn as rings (no flash). */
export function buzz(ctx, x, y, t, t0, color = C.amber, scale = 1) {
  for (let k = 0; k < 2; k++) {
    const u = (t - t0 - k * 0.45) / 1.4;
    if (u < 0 || u > 1) continue;
    ctx.beginPath(); ctx.arc(x, y, (18 + 90 * easeOut(u)) * scale, 0, Math.PI * 2);
    ctx.strokeStyle = hexA(color, 0.75 * (1 - u)); ctx.lineWidth = 4 * scale; ctx.stroke();
  }
}

/** Run the scene live (?play) or wait for the recorder. */
export function boot(render, duration) {
  window.renderFrame = render;
  window.DURATION = duration;
  const params = new URLSearchParams(location.search);
  if (params.has('t')) render(parseFloat(params.get('t')));
  else if (params.has('play')) {
    const t0 = performance.now();
    const loop = () => { render(((performance.now() - t0) / 1000) % duration); requestAnimationFrame(loop); };
    requestAnimationFrame(loop);
  } else render(0);
  document.fonts.ready.then(() => { window.READY = true; });
}
