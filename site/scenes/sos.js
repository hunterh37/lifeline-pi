// Demo video 2: "Help, fast". The whole loop across the three parts of the system:
// shoe pod (hold SOS, 15 s countdown) -> relay (POST /alerts, APNs + WebSocket fan-out) -> caregiver iPhone
// (notification, I'm on it) -> relay -> shoe (help-is-coming chime) -> settled with a note.
import {
  W, H, C, clamp, lerp, seg, ease, easeOut, smooth, window_, hexA, setup, text, label, rrect, stage,
  phone, statusBar, tabBar, caption, progress, card, buzz, boot, mark, wavePoints,
} from './common.js';

const ctx = setup();
const T = { hold: [3.6, 4.6], count: [4.6, 10.6], send: [10.6, 11.4], push: [11.8, 12.8], notif: 12.8, open: 15.0,
  ack: 18.0, back: [18.9, 19.7], chime: 19.8, settle: 22.8, settled: 23.6, end: 26.6, DUR: 31 };

const SHOE = [330, 600], RELAY = [905, 600], PHONE_X = 1352;

// real elapsed time since the button, mapped from video time (countdown is shown sped up)
const CLOCK = [[3.6, 0], [4.6, 1], [10.6, 16], [12.8, 17], [18.0, 31], [22.8, 96], [23.6, 102], [99, 102]];
function clock(t) {
  if (t < CLOCK[0][0]) return null;
  for (let i = 1; i < CLOCK.length; i++) if (t <= CLOCK[i][0]) {
    const [a, x] = CLOCK[i - 1], [b, y] = CLOCK[i];
    return x + (y - x) * (t - a) / (b - a);
  }
}
const mmss = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

// ---------- links + packets ----------
function link(x0, x1, y, lbl, active) {
  ctx.save();
  ctx.setLineDash([2, 10]); ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y);
  ctx.strokeStyle = hexA(C.lilac, 0.35 + 0.3 * active); ctx.lineWidth = 3; ctx.stroke();
  ctx.restore();
  label(ctx, lbl, (x0 + x1) / 2, y + 44, { align: 'center', size: 13, alpha: 0.75 });
}
function packet(t, [a, b], x0, x1, y, txt, color) {
  const u = (t - a) / (b - a);
  if (u < -0.1 || u > 1.25) return;
  const x = lerp(x0, x1, ease(clamp(u))), al = Math.min(seg(u, -0.1, 0.05, smooth), 1 - seg(u, 1.0, 1.25, smooth));
  ctx.save(); ctx.globalAlpha = al;
  ctx.font = `600 18px "Gill Sans"`; ctx.letterSpacing = '1px';
  const w = ctx.measureText(txt).width + 40;
  ctx.shadowColor = hexA(color, 0.6); ctx.shadowBlur = 24;
  rrect(ctx, x - w / 2, y - 20, w, 40, 20); ctx.fillStyle = color; ctx.fill();
  ctx.shadowBlur = 0;
  text(ctx, txt, x, y + 7, { size: 18, weight: 600, color: C.indigo, align: 'center', track: 1 });
  ctx.restore();
}

// ---------- the shoe pod ----------
function shoe(t) {
  const [cx, cy] = SHOE;
  label(ctx, 'Shoe pod · ESP32', cx, cy - 210, { align: 'center', size: 14 });
  // glow while counting down: steady amber, slow breathing (period 2.4 s), never a blink
  const counting = window_(t, T.hold[0], T.send[1] + 0.6, 0.5, 0.8);
  const ack = window_(t, T.back[1], T.end, 0.6, 0.6);
  if (counting > 0 || ack > 0) {
    const br = 0.85 + 0.15 * Math.sin((t * 2 * Math.PI) / 2.4);
    const g = ctx.createRadialGradient(cx, cy - 20, 0, cx, cy - 20, 220);
    const col = ack > counting ? C.teal : C.amber;
    g.addColorStop(0, hexA(col, 0.34 * Math.max(counting, ack) * br)); g.addColorStop(1, hexA(col, 0));
    ctx.fillStyle = g; ctx.fillRect(cx - 240, cy - 260, 480, 480);
  }
  // shoe silhouette
  ctx.save(); ctx.translate(cx - 175, cy + 20);
  ctx.beginPath();
  // sneaker side view, heel left, toe right
  ctx.moveTo(8, 70); ctx.lineTo(4, -10); ctx.quadraticCurveTo(6, -72, 48, -78); ctx.lineTo(96, -66);
  ctx.quadraticCurveTo(118, -52, 132, -72); ctx.lineTo(150, -112); ctx.quadraticCurveTo(170, -120, 186, -104);
  ctx.lineTo(292, -6); ctx.bezierCurveTo(332, 8, 356, 30, 352, 70); ctx.closePath();
  ctx.fillStyle = '#3A3C6B'; ctx.fill(); ctx.strokeStyle = hexA(C.lilac, 0.5); ctx.lineWidth = 2; ctx.stroke();
  ctx.strokeStyle = hexA(C.lilac, 0.35); ctx.lineWidth = 3; ctx.lineCap = 'round';
  for (let k = 0; k < 4; k++) { ctx.beginPath(); ctx.moveTo(200 + k * 22, -78 + k * 20); ctx.lineTo(186 + k * 22, -64 + k * 20); ctx.stroke(); }
  ctx.beginPath(); ctx.moveTo(40, 30); ctx.quadraticCurveTo(170, 46, 330, 40); ctx.strokeStyle = hexA(C.lilac, 0.18); ctx.lineWidth = 2; ctx.stroke();
  rrect(ctx, -2, 64, 362, 22, 11); ctx.fillStyle = '#D8D5EC'; ctx.fill();
  ctx.restore();
  // pod
  const px = cx - 20, py = cy - 70;
  rrect(ctx, px - 70, py - 44, 140, 88, 26); ctx.fillStyle = C.indigo; ctx.fill(); ctx.strokeStyle = hexA(C.lilac, 0.6); ctx.lineWidth = 2; ctx.stroke();
  // SOS button + hold ring
  ctx.beginPath(); ctx.arc(px, py, 26, 0, Math.PI * 2); ctx.fillStyle = C.purple; ctx.fill();
  text(ctx, 'SOS', px, py + 7, { size: 17, weight: 700, align: 'center', track: 1 });
  const hold = seg(t, T.hold[0], T.hold[1], (u) => u);
  if (hold > 0) {
    ctx.beginPath(); ctx.arc(px, py, 36, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * hold);
    ctx.strokeStyle = C.amber; ctx.lineWidth = 6; ctx.lineCap = 'round'; ctx.globalAlpha = 1 - seg(t, T.send[1], T.send[1] + 0.8); ctx.stroke(); ctx.globalAlpha = 1;
  }
  // finger press
  const press = window_(t, T.hold[0] - 0.5, T.hold[1] + 0.3, 0.4, 0.4);
  if (press > 0) {
    ctx.save(); ctx.globalAlpha = press;
    ctx.beginPath(); ctx.arc(px + 4, py - 6 - 10 * (1 - press), 22, 0, Math.PI * 2); ctx.fillStyle = hexA(C.white, 0.25); ctx.fill();
    ctx.restore();
  }
  // countdown
  const ca = window_(t, T.count[0], T.send[1] + 0.4, 0.4, 0.5);
  if (ca > 0) {
    const n = Math.max(0, Math.ceil(15 - 15 * clamp((t - T.count[0]) / (T.count[1] - T.count[0]))));
    text(ctx, String(n), cx, cy + 180, { size: 92, weight: 600, align: 'center', color: C.amber, alpha: ca });
    label(ctx, 'Press once to cancel · sped up 2.5×', cx, cy + 222, { align: 'center', size: 13, alpha: ca * 0.8 });
    // soft beep notes, once per countdown second
    for (let k = 0; k < 15; k++) {
      const tk = T.count[0] + k * 0.4, u = (t - tk) / 1.1;
      if (u < 0 || u > 1 || t > T.send[0] + 0.5) continue;
      text(ctx, '·', px + 90 + 40 * u, py - 20 - 50 * u, { size: 40, color: C.amber, alpha: 0.8 * (1 - u) });
    }
  }
  // chime: rising notes + spoken line
  const ch = window_(t, T.chime, T.end + 0.2, 0.5, 0.6);
  if (ch > 0) {
    for (let k = 0; k < 3; k++) {
      const u = (t - T.chime - k * 0.35) / 1.8;
      if (u < 0 || u > 1) continue;
      text(ctx, '♪', px + 80 + k * 28, py - 30 - 90 * easeOut(u), { size: 34, color: C.tealLight, alpha: 1 - u });
    }
    ctx.save(); ctx.globalAlpha = ch;
    rrect(ctx, cx - 150, cy + 132, 300, 64, 32); ctx.fillStyle = C.teal; ctx.fill();
    text(ctx, '“Help is coming.”', cx, cy + 173, { size: 26, weight: 600, align: 'center' });
    ctx.restore();
  }
}

// ---------- the relay ----------
const LOG = [
  [11.1, 'POST /alerts  ·  sos  ·  201', C.amber], [11.6, '→ APNs push  ·  2 caregivers', C.lilac], [12.0, '→ WebSocket broadcast', C.lilac],
  [18.5, 'POST /alerts/42/ack  ·  Anna', C.tealLight], [19.0, '→ shoe  ·  play chime', C.tealLight], [23.4, 'resolved  ·  note saved', C.tealLight],
];
function relay(t) {
  const [cx, cy] = RELAY, w = 330, h = 250, x = cx - w / 2, y = cy - h / 2;
  label(ctx, 'Relay · FastAPI', cx, cy - 210, { align: 'center', size: 14 });
  ctx.save(); ctx.shadowColor = 'rgba(0,0,0,0.35)'; ctx.shadowBlur = 40; ctx.shadowOffsetY = 14;
  rrect(ctx, x, y, w, h, 24); ctx.fillStyle = C.night; ctx.fill(); ctx.restore();
  rrect(ctx, x, y, w, h, 24); ctx.strokeStyle = hexA(C.lilac, 0.35); ctx.lineWidth = 2; ctx.stroke();
  ctx.beginPath(); ctx.arc(x + 28, y + 32, 6, 0, Math.PI * 2); ctx.fillStyle = C.tealLight; ctx.fill();
  ctx.beginPath(); ctx.arc(x + 28, y + 32, 11, 0, Math.PI * 2); ctx.fillStyle = hexA(C.tealLight, 0.2); ctx.fill();
  label(ctx, 'online · :8000', x + 46, y + 38, { size: 13, color: C.tealLight });
  const shown = LOG.filter(([at]) => t >= at).slice(-5);
  shown.forEach(([at, s, col], i) => {
    const a = seg(t, at, at + 0.4);
    ctx.save(); ctx.globalAlpha = a;
    ctx.font = '500 17px "SF Mono", Menlo, monospace'; ctx.fillStyle = col;
    ctx.fillText(s, x + 24, y + 84 + i * 34 + (1 - a) * 8);
    ctx.restore();
  });
  if (!shown.length) { ctx.font = '500 17px "SF Mono", Menlo, monospace'; ctx.fillStyle = hexA(C.nightText, 0.5); ctx.fillText('heartbeat ok  ·  batt 82%', x + 24, y + 84); }
  // elapsed clock
  const c = clock(t);
  if (c !== null) {
    const a = seg(t, 3.6, 4.0) * (1 - seg(t, T.end, T.end + 0.5));
    label(ctx, 'Since the button', cx, cy + 186, { align: 'center', size: 13, alpha: a });
    text(ctx, mmss(c), cx, cy + 250, { size: 64, weight: 600, align: 'center', alpha: a, color: t > T.settled ? C.tealLight : C.white });
  }
}

// ---------- the caregiver's phone ----------
function calm(g, w, h) {
  g.fillStyle = C.haze; g.fillRect(0, 0, w, h);
  statusBar(g, w);
  mark(g, w / 2 - 58, 98, 26);
  text(g, 'EchoStep', w / 2 - 38, 107, { size: 22, weight: 600, color: C.indigo, track: 0.6 });
  text(g, 'Alerts', 26, 168, { size: 40, weight: 600, color: C.indigo });
  rrect(g, 18, 196, w - 36, 300, 24); g.fillStyle = C.white; g.fill();
  const pts = wavePoints(w / 2, 300, 110);
  g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
  g.strokeStyle = C.purple; g.lineWidth = 8; g.lineCap = 'round'; g.stroke();
  g.beginPath(); g.arc(w / 2 + 64, 300, 12, 0, Math.PI * 2); g.fillStyle = C.teal; g.fill();
  text(g, 'All calm', w / 2, 420, { size: 32, weight: 600, color: C.indigo, align: 'center' });
  text(g, 'Nobody needs you right now.', w / 2, 456, { size: 19, color: C.muted, align: 'center' });
  rrect(g, 18, 516, w - 36, 92, 22); g.fillStyle = C.white; g.fill();
  g.beginPath(); g.arc(50, 562, 7, 0, Math.PI * 2); g.fillStyle = C.teal; g.fill();
  text(g, 'Mom · EchoStep', 72, 556, { size: 19, weight: 600, color: C.indigo });
  text(g, 'Online · battery 82% · walked 1.2 km today', 72, 580, { size: 15, color: C.muted });
  tabBar(g, w, h, 'Alerts');
}

function detail(t) {
  return (g, w, h) => {
    g.fillStyle = C.haze; g.fillRect(0, 0, w, h);
    statusBar(g, w);
    text(g, '‹ Alerts', 22, 104, { size: 20, color: C.purple });
    const settled = seg(t, T.settled, T.settled + 0.6);
    const acked = seg(t, T.ack + 0.2, T.ack + 0.7);
    // header card: amber while open, teal once settled (colour eases, never flashes)
    rrect(g, 18, 126, w - 36, 200, 24); g.fillStyle = settled > 0.5 ? C.teal : C.amber; g.fill();
    label(g, settled > 0.5 ? 'Settled' : acked > 0.5 ? 'Status · acknowledged' : 'Status · open', 40, 164, { color: settled > 0.5 ? C.white : C.indigo, size: 12 });
    text(g, 'SOS: Mom', 40, 214, { size: 40, weight: 600, color: settled > 0.5 ? C.white : C.indigo });
    text(g, 'Held the button · living room', 40, 250, { size: 19, color: settled > 0.5 ? C.white : C.indigo });
    const c = clock(t) ?? 0;
    text(g, `t+${mmss(c)}`, 40, 296, { size: 22, weight: 600, color: settled > 0.5 ? C.white : C.indigo });
    // timeline rows
    const rows = [[T.notif, 'Alert received', 'echostep-01 · 0.4 s after send'], [T.ack + 0.2, 'You’re on it', 'Mom heard “help is coming”'], [T.settled, 'Settled', '“Mom’s okay. Sat her down, no injury.”']];
    rrect(g, 18, 344, w - 36, 220, 24); g.fillStyle = C.white; g.fill();
    label(g, 'Timeline', 40, 380, { color: C.muted, size: 12 });
    rows.filter(([at]) => t >= at).forEach(([at, a, b], i) => {
      const al = seg(t, at, at + 0.5);
      g.save(); g.globalAlpha = al;
      g.beginPath(); g.arc(46, 418 + i * 54, 6, 0, Math.PI * 2); g.fillStyle = i === 0 ? C.amber : C.teal; g.fill();
      text(g, a, 66, 424 + i * 54, { size: 19, weight: 600, color: C.indigo });
      text(g, b, 66, 446 + i * 54, { size: 15, color: C.muted });
      g.restore();
    });
    // buttons
    const by = 590;
    if (acked < 1) {
      g.save(); g.globalAlpha = 1 - acked;
      rrect(g, 18, by, w - 36, 70, 35); g.fillStyle = C.indigo; g.fill();
      text(g, 'I’m on it', w / 2, by + 44, { size: 24, weight: 600, align: 'center' });
      rrect(g, 18, by + 84, w - 36, 64, 32); g.strokeStyle = C.indigo; g.lineWidth = 2; g.stroke();
      text(g, 'Call Mom', w / 2, by + 124, { size: 21, weight: 600, align: 'center', color: C.indigo });
      g.restore();
    }
    if (acked > 0 && settled < 1) {
      g.save(); g.globalAlpha = acked * (1 - settled);
      rrect(g, 18, by, w - 36, 70, 35); g.strokeStyle = C.teal; g.lineWidth = 2.5; g.stroke();
      text(g, 'Mark as settled', w / 2, by + 44, { size: 23, weight: 600, align: 'center', color: C.teal });
      g.restore();
    }
    // taps
    for (const [at, y] of [[T.ack - 0.3, by + 35], [T.settle, by + 35]]) {
      const u = (t - at) / 0.9;
      if (u > 0 && u < 1) { g.beginPath(); g.arc(w / 2, y, 24 + 40 * easeOut(u), 0, Math.PI * 2); g.fillStyle = hexA(C.indigo, 0.2 * (1 - u)); g.fill(); }
    }
    tabBar(g, w, h, 'Alerts');
  };
}

function phoneScreen(t) {
  return (g, w, h) => {
    const op = seg(t, T.open, T.open + 0.5);
    if (op < 1) calm(g, w, h);
    if (op > 0) { g.save(); g.globalAlpha = op; detail(t)(g, w, h); g.restore(); }
    // notification banner
    const nb = window_(t, T.notif, T.open + 0.3, 0.5, 0.4);
    if (nb > 0) {
      const y = lerp(-140, 58, easeOut(nb));
      g.save(); g.shadowColor = 'rgba(43,45,92,0.3)'; g.shadowBlur = 30; g.shadowOffsetY = 10;
      rrect(g, 14, y, w - 28, 112, 26); g.fillStyle = 'rgba(255,255,255,0.97)'; g.fill(); g.restore();
      mark(g, 50, y + 38, 30);
      label(g, 'EchoStep', 76, y + 44, { color: C.muted, size: 12 });
      text(g, 'now', w - 34, y + 44, { size: 15, color: C.muted, align: 'right' });
      rrect(g, 30, y + 60, 6, 38, 3); g.fillStyle = C.amber; g.fill();
      text(g, 'SOS from Mom', 48, y + 78, { size: 21, weight: 600, color: C.indigo });
      text(g, 'Held the button · living room · I’m on it?', 48, y + 100, { size: 15, color: C.muted });
      const u = (t - (T.open - 0.4)) / 0.9;
      if (u > 0 && u < 1) { g.beginPath(); g.arc(w / 2, y + 60, 26 + 40 * easeOut(u), 0, Math.PI * 2); g.fillStyle = hexA(C.indigo, 0.18 * (1 - u)); g.fill(); }
    }
  };
}

// ---------- frame ----------
const BEATS = [
  { a: 3.2, b: T.count[0], label: '01 · Trigger', title: 'Hold one button', sub: 'One second on the shoe pod is all it takes.', color: C.amber },
  { a: T.count[0], b: T.send[0], label: '02 · Countdown', title: 'Fifteen seconds to cancel', sub: 'Steady beeps and an amber glow. Nothing flashes.', color: C.amber },
  { a: T.send[0], b: T.notif, label: '03 · Send', title: 'The relay fans it out', sub: 'Wi-Fi or USB in. Push and WebSocket out to every caregiver.', color: C.amber },
  { a: T.notif, b: T.ack, label: '04 · Notify', title: 'Anna’s phone lights up', sub: 'Seventeen seconds after the button, wherever she is.', color: C.amber },
  { a: T.ack, b: T.settle, label: '05 · Acknowledge', title: 'One tap: I’m on it', sub: 'The shoe plays a chime. Mom hears that help is coming.', color: C.tealLight },
  { a: T.settle, b: T.end + 0.4, label: '06 · Settle', title: 'Calm, after', sub: 'Marked settled with a note, kept in the history.', color: C.tealLight },
];
const STEPS = [
  { name: 'Trigger', a: 3.2, b: T.count[0], color: C.amber }, { name: 'Countdown', a: T.count[0], b: T.send[0], color: C.amber },
  { name: 'Send', a: T.send[0], b: T.notif, color: C.amber }, { name: 'Notify', a: T.notif, b: T.ack, color: C.amber },
  { name: 'Acknowledge', a: T.ack, b: T.settle, color: C.tealLight }, { name: 'Settle', a: T.settle, b: T.end, color: C.tealLight },
];

function render(t) {
  stage(ctx);
  const y = RELAY[1];
  link(SHOE[0] + 190, RELAY[0] - 180, y, 'Wi-Fi or USB', window_(t, T.send[0], T.send[1] + 0.3) + window_(t, T.back[0], T.back[1] + 0.3));
  link(RELAY[0] + 180, PHONE_X - 30, y, 'APNs push + WebSocket', window_(t, T.push[0], T.push[1] + 0.3) + window_(t, T.ack, T.back[0] + 0.3));
  shoe(t);
  relay(t);
  packet(t, T.send, SHOE[0] + 190, RELAY[0] - 180, y, 'SOS', C.amber);
  packet(t, T.push, RELAY[0] + 180, PHONE_X - 30, y, 'Alert · Mom', C.amber);
  packet(t, [T.ack + 0.1, T.ack + 0.85], PHONE_X - 30, RELAY[0] + 180, y, 'I’m on it', C.tealLight);
  packet(t, T.back, RELAY[0] - 180, SHOE[0] + 190, y, 'Chime', C.tealLight);

  phone(ctx, PHONE_X, 84, 452, 920, phoneScreen(t), { dx: 0 });
  buzz(ctx, PHONE_X + 226, 544, t, T.notif + 0.2, C.amber, 3.2);
  label(ctx, 'iPhone · Anna, caregiver', PHONE_X + 226, 1040, { align: 'center', size: 13, alpha: 0.7 });

  caption(ctx, BEATS, t);
  progress(ctx, STEPS, t, { w: 1160, alpha: seg(t, 3.0, 3.6) * (1 - seg(t, T.end, T.end + 0.6)) });
  card(ctx, 1 - seg(t, 2.5, 3.3), { kicker: 'EchoStep · demo 2 of 2', title: 'Help, fast', sub: 'One button. One tap. Help is coming.', draw: seg(t, 0.1, 1.5) });
  card(ctx, seg(t, T.end, T.end + 0.9), { kicker: 'EchoStep · the Steady brand', title: 'Calm before, during and after.', sub: 'Shoe pod → relay → phone, and back, in seconds.', draw: seg(t, T.end + 0.3, T.end + 1.8) });
}

boot(render, T.DUR);
