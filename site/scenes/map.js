// Demo video 1: "Map the room". EchoStep walks one lap of the living room from server/app/sonar/sim.py,
// the sonar echoes build a 3D point map, the room is saved as normal, a laundry basket appears,
// the shoe buzzes before the trip and the app flags the basket as NEW.
import {
  W, H, C, clamp, lerp, seg, ease, easeOut, smooth, window_, rng, hexA, setup, text, label, rrect, stage,
  phone, statusBar, tabBar, caption, progress, card, buzz, boot, mark,
} from './common.js';

const ctx = setup();

// ---------- the room (metres), same as server/app/sonar/sim.py ----------
const ROOM = [5.0, 4.0];
const BOXES = {
  table_top: [2.0, 1.45, 0.70, 3.0, 2.25, 0.75],
  leg1: [2.03, 1.48, 0, 2.08, 1.53, 0.70], leg2: [2.92, 1.48, 0, 2.97, 1.53, 0.70],
  leg3: [2.03, 2.17, 0, 2.08, 2.22, 0.70], leg4: [2.92, 2.17, 0, 2.97, 2.22, 0.70],
  sofa: [0.3, 3.15, 0, 2.4, 3.95, 0.85],
  shelf: [4.6, 0.15, 0, 4.95, 1.3, 1.8],
  box: [3.85, 2.45, 0, 4.2, 2.75, 0.22],
};
const RUG = [2.1, 0.35, 3.1, 1.25];
const BASKET = [3.35, 0.88, 0, 3.65, 1.18, 0.28];

// ---------- timeline ----------
const T = {
  intro: [0, 3.2], lap1: [4.0, 14.6], tap: 15.4, drop: [17.0, 18.4], lap2: [19.0, 21.0],
  detour: [23.0, 26.4], end: 29.2, DUR: 34,
};
const V_LAP = 0.9;

// ---------- walker motion: path segments with a trapezoid speed profile ----------
function polyLen(pts) { let L = 0; for (let i = 1; i < pts.length; i++) L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); return L; }
function along(pts, s) {
  for (let i = 1; i < pts.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], l = Math.hypot(bx - ax, by - ay);
    if (s <= l || i === pts.length - 1) { const u = clamp(s / l); return { x: ax + (bx - ax) * u, y: ay + (by - ay) * u, yaw: Math.atan2(by - ay, bx - ax) }; }
    s -= l;
  }
}
function trap(u, fa, fd) { // distance fraction for accel fraction fa, decel fraction fd
  const vmax = 1 / (1 - fa / 2 - fd / 2);
  if (u <= 0) return 0; if (u >= 1) return 1;
  if (u < fa) return vmax * u * u / (2 * fa);
  if (u < 1 - fd) return vmax * (fa / 2 + (u - fa));
  const r = 1 - u; return 1 - vmax * r * r / (2 * fd);
}
const SEGS = [
  { t0: T.lap1[0], t1: T.lap1[1], pts: [[1, 0.8], [4, 0.8], [4, 1.85], [3.4, 2.7], [1, 2.7], [1, 0.8]], fa: 0.05, fd: 0.05 },
  { t0: T.lap2[0], t1: T.lap2[1], pts: [[1, 0.8], [2.62, 0.8]], fa: 0.12, fd: 0.38 },
  { t0: T.detour[0], t1: T.detour[1], pts: [[2.62, 0.8], [2.92, 0.40], [3.9, 0.40], [4.12, 0.74]], fa: 0.15, fd: 0.2 },
];
SEGS.forEach((s) => (s.L = polyLen(s.pts)));
const segAt = (sg, t) => along(sg.pts, sg.L * trap((t - sg.t0) / (sg.t1 - sg.t0), sg.fa, sg.fd));

function walker(t) {
  let last = { x: 1, y: 0.8, yaw: 0 };
  for (const sg of SEGS) {
    if (t < sg.t0) {
      // standing before this segment: turn smoothly toward its heading in the last 0.7 s
      const nxt = along(sg.pts, 0.01);
      const u = seg(t, sg.t0 - 0.7, sg.t0, smooth);
      let d = nxt.yaw - last.yaw; d = ((d + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
      return { ...last, yaw: last.yaw + d * u, moving: false };
    }
    if (t <= sg.t1) return { ...segAt(sg, t), moving: true };
    last = segAt(sg, sg.t1);
  }
  return { ...last, moving: false };
}

// ---------- sonar: 2D ray cast against walls and box footprints (grazing echoes are lost, like an HC-SR04) ----------
function rayHit(ox, oy, dx, dy, withBasket) {
  let best = null;
  const walls = [[1, 0, 0], [-1, 0, ROOM[0]], [0, 1, 0], [0, -1, ROOM[1]]];
  for (const [nx, ny, v] of walls) {
    const axisD = nx !== 0 ? dx : dy, o = nx !== 0 ? ox : oy;
    if (Math.abs(axisD) < 1e-9) continue;
    const t = (v - o) / axisD;
    if (t > 0 && (!best || t < best.t)) best = { t, n: [nx, ny], z: [0.03, 1.15], kind: 'wall' };
  }
  const boxes = Object.entries(BOXES).map(([k, b]) => [k, b]);
  if (withBasket) boxes.push(['basket', BASKET]);
  for (const [k, b] of boxes) {
    let tmin = -Infinity, tmax = Infinity, n = null;
    for (const [o, d, lo, hi, nn] of [[ox, dx, b[0], b[3], [1, 0]], [oy, dy, b[1], b[4], [0, 1]]]) {
      if (Math.abs(d) < 1e-12) { if (o < lo || o > hi) { tmin = Infinity; break; } continue; }
      let t1 = (lo - o) / d, t2 = (hi - o) / d;
      const enter = Math.min(t1, t2);
      if (enter > tmin) { tmin = enter; n = [nn[0] * (d > 0 ? -1 : 1), nn[1] * (d > 0 ? -1 : 1)]; }
      tmax = Math.min(tmax, Math.max(t1, t2));
    }
    if (tmin > 0 && tmin <= tmax && (!best || tmin < best.t)) best = { t: tmin, n, z: [b[2], Math.min(b[5], 1.2)], kind: k };
  }
  if (!best || best.t > 3.2) return null;
  const cosi = Math.abs(best.n[0] * dx + best.n[1] * dy);
  if (cosi < Math.cos((72 * Math.PI) / 180)) return null;
  return best;
}

const POINTS = [];   // {x, y, z, t, isNew}
const FOOT = [];     // {x, y, yaw, side, t}
(() => {
  const r = rng(7);
  for (let t = T.lap1[0] - 0.8; t < T.end; t += 1 / 20) {
    const w = walker(t);
    if (!w.moving && r() < 0.8) continue;
    const ox = w.x + 0.12 * Math.cos(w.yaw), oy = w.y + 0.12 * Math.sin(w.yaw);
    for (const off of [0, (Math.floor(t * 20) % 2 ? 1 : -1) * 0.7]) {
      const a = w.yaw + off + (r() - 0.5) * 0.36;
      const hit = rayHit(ox, oy, Math.cos(a), Math.sin(a), t > T.drop[1]);
      if (!hit) continue;
      const hx = ox + Math.cos(a) * hit.t, hy = oy + Math.sin(a) * hit.t;
      const tx = -hit.n[1], ty = hit.n[0];
      for (let k = 0; k < 3; k++) {
        const j = (r() - 0.5) * 0.09, zr = r();
        const z = lerp(hit.z[0], hit.z[1], hit.kind === 'wall' ? zr * zr : zr);
        POINTS.push({ x: hx + tx * j + (r() - 0.5) * 0.015, y: hy + ty * j + (r() - 0.5) * 0.015, z, t: t + k * 0.01, isNew: hit.kind === 'basket' });
      }
    }
  }
  // footprints every 0.55 m along each walking segment
  let side = 1;
  for (const sg of SEGS) {
    let next = 0;
    for (let t = sg.t0; t <= sg.t1; t += 1 / 60) {
      const s = sg.L * trap((t - sg.t0) / (sg.t1 - sg.t0), sg.fa, sg.fd);
      if (s >= next) { const p = along(sg.pts, s); FOOT.push({ ...p, side, t }); side = -side; next += 0.55; }
    }
  }
})();
const BASKET_SEEN = POINTS.find((p) => p.isNew)?.t ?? 20.4;
// trip warning: the first moment the basket is 0.9 m or less ahead of the toe
const WARN = (() => { for (let t = T.lap2[0]; t < T.lap2[1]; t += 0.01) { if (BASKET[0] - (walker(t).x + 0.12) <= 0.9) return t; } return 20.6; })();

// ---------- iso projection ----------
const K = 126, OX = 600, OY = 368;
const P = (x, y, z = 0) => [OX + (x - y) * K * 0.866, OY + (x + y) * K * 0.5 - z * K];
function poly(pts, fill, stroke, lw = 1.5) {
  ctx.beginPath(); pts.forEach(([x, y, z], i) => { const [sx, sy] = P(x, y, z); i ? ctx.lineTo(sx, sy) : ctx.moveTo(sx, sy); }); ctx.closePath();
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
}
function box(b, fill, stroke, lw) {
  const [x0, y0, z0, x1, y1, z1] = b;
  poly([[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]], fill, stroke, lw);
  poly([[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], fill, stroke, lw);
  poly([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], fill, stroke, lw);
}
const zColor = (z, a) => (z < 0.25 ? hexA('#9C8BE0', a) : z < 0.8 ? hexA('#B9AEEC', a) : hexA('#E4E0F7', a));

function drawRoom(t) {
  const [Wd, Dp] = ROOM;
  // floor
  poly([[0, 0], [Wd, 0], [Wd, Dp], [0, Dp]], hexA(C.night, 0.9), hexA(C.lilac, 0.25), 2);
  ctx.save(); ctx.strokeStyle = hexA(C.lilac, 0.07); ctx.lineWidth = 1;
  for (let x = 0.5; x < Wd; x += 0.5) { ctx.beginPath(); ctx.moveTo(...P(x, 0)); ctx.lineTo(...P(x, Dp)); ctx.stroke(); }
  for (let y = 0.5; y < Dp; y += 0.5) { ctx.beginPath(); ctx.moveTo(...P(0, y)); ctx.lineTo(...P(Wd, y)); ctx.stroke(); }
  ctx.restore();
  // far walls, low and translucent
  poly([[0, 0, 0], [Wd, 0, 0], [Wd, 0, 1.25], [0, 0, 1.25]], hexA(C.lilac, 0.035), hexA(C.lilac, 0.12), 1);
  poly([[0, 0, 0], [0, Dp, 0], [0, Dp, 1.25], [0, 0, 1.25]], hexA(C.lilac, 0.05), hexA(C.lilac, 0.12), 1);
  poly([[RUG[0], RUG[1]], [RUG[2], RUG[1]], [RUG[2], RUG[3]], [RUG[0], RUG[3]]], hexA(C.purple, 0.10), hexA(C.purple, 0.25), 1);
  // ghost furniture: faint while mapping, a steady teal outline once saved as normal
  const saved = seg(t, T.tap, T.tap + 0.9);
  const glow = saved * (1 - 0.55 * seg(t, T.tap + 1.6, T.tap + 3));
  const order = Object.values(BOXES).sort((a, b) => a[0] + a[1] - (b[0] + b[1]));
  for (const b of order) box(b, hexA(C.lilac, 0.03 + 0.03 * saved), glow > 0.01 ? hexA(C.tealLight, 0.15 + 0.5 * glow) : hexA(C.lilac, 0.10), 1.2);
}

function drawBasket(t) {
  const u = seg(t, T.drop[0], T.drop[1], easeOut);
  if (u <= 0) return;
  const lift = (1 - u) * 1.3;
  const [cx, cy] = P((BASKET[0] + BASKET[3]) / 2, (BASKET[1] + BASKET[4]) / 2);
  ctx.save(); ctx.globalAlpha = u;
  ctx.beginPath(); ctx.ellipse(cx, cy, 34 * (0.5 + 0.5 * u), 18 * (0.5 + 0.5 * u), 0, 0, Math.PI * 2); ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.fill();
  const b = [BASKET[0], BASKET[1], BASKET[2] + lift, BASKET[3], BASKET[4], BASKET[5] + lift];
  const hl = seg(t, WARN, WARN + 0.6);
  box(b, hexA(hl > 0 ? C.amber : '#B9A58A', 0.22 + 0.1 * hl), hexA(hl > 0 ? C.amber : '#D8C9AE', 0.6 + 0.4 * hl), 2 + hl);
  ctx.restore();
}

function drawPoints(t) {
  for (const p of POINTS) {
    if (p.t > t) break;
    const age = t - p.t, a = clamp(age / 0.35);
    const [sx, sy] = P(p.x, p.y, p.z);
    if (p.isNew) { ctx.fillStyle = hexA(C.amber, 0.95 * a); ctx.fillRect(sx - 2.5, sy - 2.5, 5, 5); continue; }
    ctx.fillStyle = zColor(p.z, 0.85 * a);
    ctx.fillRect(sx - 2, sy - 2, 4, 4);
    if (age < 0.6) { ctx.fillStyle = hexA(C.white, 0.35 * (1 - age / 0.6)); ctx.fillRect(sx - 3.5, sy - 3.5, 7, 7); }
  }
}

function drawPath(t) {
  ctx.save(); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  for (const sg of SEGS) {
    if (t < sg.t0) break;
    ctx.beginPath();
    for (let tt = sg.t0; tt <= Math.min(t, sg.t1); tt += 0.05) { const p = segAt(sg, tt); const [x, y] = P(p.x, p.y); tt === sg.t0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y); }
    ctx.strokeStyle = hexA(C.tealLight, 0.55); ctx.lineWidth = 3; ctx.stroke();
  }
  for (const f of FOOT) {
    if (f.t > t) break;
    const a = 0.55 * (1 - clamp((t - f.t) / 9)) + 0.12;
    const px = f.x - Math.sin(f.yaw) * 0.08 * f.side, py = f.y + Math.cos(f.yaw) * 0.08 * f.side;
    footShape(px, py, f.yaw, 0.20, 0.075, hexA(C.tealLight, a));
  }
  ctx.restore();
}

function footShape(x, y, yaw, L, Wd, fill) {
  const c = Math.cos(yaw), s = Math.sin(yaw);
  const pts = [[-L / 2, -Wd / 2], [L / 2, -Wd / 2 * 0.8], [L / 2 + 0.03, 0], [L / 2, Wd / 2 * 0.8], [-L / 2, Wd / 2]]
    .map(([u, v]) => [x + u * c - v * s, y + u * s + v * c, 0.01]);
  poly(pts, fill);
}

function drawShoe(t) {
  const w = walker(t);
  const ox = w.x + 0.14 * Math.cos(w.yaw), oy = w.y + 0.14 * Math.sin(w.yaw);
  // sonar cone on the floor, steady
  const [sx, sy] = P(ox, oy, 0.05);
  const R = 1.15, half = 0.21;
  const tip = (a) => P(ox + Math.cos(w.yaw + a) * R, oy + Math.sin(w.yaw + a) * R, 0.05);
  const g = ctx.createRadialGradient(sx, sy, 0, sx, sy, R * K);
  g.addColorStop(0, hexA(C.lilac, 0.32)); g.addColorStop(1, hexA(C.lilac, 0));
  ctx.beginPath(); ctx.moveTo(sx, sy);
  for (let a = -half; a <= half + 1e-6; a += half / 8) ctx.lineTo(...tip(a));
  ctx.closePath(); ctx.fillStyle = g; ctx.fill();
  // slow echo arcs travelling out (movement, never a flash)
  if (t > T.lap1[0] - 0.8) for (let k = 0; k < 3; k++) {
    const u = ((t * 1.1 + k / 3) % 1);
    ctx.beginPath();
    for (let a = -half; a <= half + 1e-6; a += half / 8) {
      const [x, y] = P(ox + Math.cos(w.yaw + a) * R * u, oy + Math.sin(w.yaw + a) * R * u, 0.05);
      a === -half ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.strokeStyle = hexA(C.lilac, 0.45 * (1 - u)); ctx.lineWidth = 2; ctx.stroke();
  }
  // the shoe + pod
  footShape(w.x, w.y, w.yaw, 0.30, 0.12, C.white);
  const [px, py] = P(w.x + 0.03 * Math.cos(w.yaw), w.y + 0.03 * Math.sin(w.yaw), 0.07);
  ctx.beginPath(); ctx.arc(px, py, 9, 0, Math.PI * 2); ctx.fillStyle = C.purple; ctx.fill();
  ctx.beginPath(); ctx.arc(px, py, 9, 0, Math.PI * 2); ctx.strokeStyle = C.white; ctx.lineWidth = 2; ctx.stroke();
  // trip warning: two buzzes, a measured line to the basket
  buzz(ctx, px, py, t, WARN, C.amber);
  const wl = window_(t, WARN, T.detour[0] + 0.4, 0.4, 0.6);
  if (wl > 0) {
    const [bx, by] = P(BASKET[0], (BASKET[1] + BASKET[4]) / 2, 0.02);
    ctx.save(); ctx.globalAlpha = wl; ctx.setLineDash([8, 8]);
    ctx.beginPath(); ctx.moveTo(...P(ox, oy, 0.02)); ctx.lineTo(bx, by); ctx.strokeStyle = C.amber; ctx.lineWidth = 2.5; ctx.stroke();
    ctx.setLineDash([]);
    const [mx, my] = P((ox + BASKET[0]) / 2, oy - 0.15, 0.02);
    rrect(ctx, mx - 42, my - 40, 84, 34, 17); ctx.fillStyle = C.amber; ctx.fill();
    text(ctx, '0.9 m', mx, my - 16, { size: 20, weight: 600, color: C.indigo, align: 'center' });
    ctx.restore();
    label(ctx, 'bzz · bzz', px + 24, py - 30, { color: C.amber, alpha: wl, size: 15 });
  }
}

// ---------- the phone: Map tab ----------
function mapScreen(t) {
  return (g, w, h) => {
    g.fillStyle = C.haze; g.fillRect(0, 0, w, h);
    statusBar(g, w);
    mark(g, w / 2 - 50, 98, 26);
    text(g, 'Lifeline', w / 2 - 30, 107, { size: 22, weight: 600, color: C.indigo, track: 0.6 });
    text(g, 'Map', 26, 168, { size: 40, weight: 600, color: C.indigo });
    label(g, 'EchoStep · walking', w - 26, 168, { color: C.teal, align: 'right', size: 12, alpha: t > T.lap1[0] ? 1 : 0.4 });

    // map card
    const mx = 18, my = 190, mw = w - 36, mh = 340;
    rrect(g, mx, my, mw, mh, 22); g.fillStyle = C.white; g.fill();
    const pad = 22, s = (mw - 2 * pad) / ROOM[0], ox = mx + pad, oy = my + 56;
    const Q = (x, y) => [ox + x * s, oy + y * s];
    rrect(g, ox, oy, ROOM[0] * s, ROOM[1] * s, 8); g.fillStyle = '#F7F6FC'; g.fill(); g.strokeStyle = C.rule; g.lineWidth = 1; g.stroke();
    for (const p of POINTS) {
      if (p.t > t) break;
      const [x, y] = Q(p.x, p.y);
      g.fillStyle = p.isNew ? C.amber : hexA(p.z > 0.6 ? C.indigo : C.purple, 0.75);
      g.fillRect(x - 1.5, y - 1.5, 3, 3);
    }
    g.beginPath();
    for (const sg of SEGS) { if (t < sg.t0) break; for (let tt = sg.t0; tt <= Math.min(t, sg.t1); tt += 0.1) { const p = segAt(sg, tt); const [x, y] = Q(p.x, p.y); tt === sg.t0 ? g.moveTo(x, y) : g.lineTo(x, y); } }
    g.strokeStyle = hexA(C.teal, 0.8); g.lineWidth = 2.5; g.stroke();
    const wk = walker(t), [wx, wy] = Q(wk.x, wk.y);
    g.beginPath(); g.arc(wx, wy, 7, 0, Math.PI * 2); g.fillStyle = C.indigo; g.fill();
    g.beginPath(); g.arc(wx, wy, 7, 0, Math.PI * 2); g.strokeStyle = C.white; g.lineWidth = 2; g.stroke();
    if (t > T.drop[1] && t > BASKET_SEEN) {
      const [bx, by] = Q(BASKET[0], BASKET[1]);
      g.strokeStyle = C.amber; g.lineWidth = 2.5; rrect(g, bx - 3, by - 3, (BASKET[3] - BASKET[0]) * s + 6, (BASKET[4] - BASKET[1]) * s + 6, 4); g.stroke();
    }
    // header row: baseline chip + pin button
    const saved = seg(t, T.tap, T.tap + 0.5);
    if (saved > 0) {
      g.save(); g.globalAlpha = saved;
      rrect(g, mx + 18, my + 14, 196, 30, 15); g.fillStyle = hexA(C.teal, 0.12); g.fill();
      g.beginPath(); g.arc(mx + 34, my + 29, 5, 0, Math.PI * 2); g.fillStyle = C.teal; g.fill();
      label(g, 'Saved as normal', mx + 46, my + 34, { color: C.teal, size: 12, track: 1.6 });
      g.restore();
    } else label(g, 'Live map · 5 cm voxels', mx + 20, my + 34, { color: C.muted, size: 12, track: 1.6 });
    const pbx = mx + mw - 38, pby = my + 29;
    g.beginPath(); g.arc(pbx, pby, 17, 0, Math.PI * 2); g.fillStyle = saved > 0 ? C.teal : C.indigo; g.fill();
    g.beginPath(); g.arc(pbx, pby - 3, 5, 0, Math.PI * 2); g.fillStyle = C.white; g.fill();
    g.beginPath(); g.moveTo(pbx - 3, pby); g.lineTo(pbx, pby + 8); g.lineTo(pbx + 3, pby); g.fill();
    const tap = (t - (T.tap - 0.35)) / 0.9;
    if (tap > 0 && tap < 1) { g.beginPath(); g.arc(pbx, pby, 20 + 26 * easeOut(tap), 0, Math.PI * 2); g.fillStyle = hexA(C.indigo, 0.22 * (1 - tap)); g.fill(); }
    const n = POINTS.findIndex((p) => p.t > t), count = n < 0 ? POINTS.length : n;
    const steps = FOOT.filter((f) => f.t <= t).length;
    text(g, `${count.toLocaleString('en-US')} points`, mx + 20, my + mh - 20, { size: 17, weight: 600, color: C.indigo });
    text(g, `${steps} steps · 0.9 m/s`, mx + mw - 20, my + mh - 20, { size: 17, color: C.muted, align: 'right' });

    // hazards card
    const hy = 546;
    rrect(g, 18, hy, w - 36, 228, 22); g.fillStyle = C.white; g.fill();
    label(g, 'Hazards', 38, hy + 36, { color: C.muted, size: 12 });
    const rows = [
      { at: BASKET_SEEN, name: 'Laundry basket', sub: '28 cm · in your lane', isNew: true },
      { at: 11.2, name: 'Parcel', sub: '22 cm · by the table' },
      { at: 6.4, name: 'Rug edge', sub: '3 cm · hallway' },
    ].filter((r) => t >= r.at);
    rows.forEach((r, i) => {
      const a = seg(t, r.at, r.at + 0.5);
      const y = hy + 56 + i * 54 - (1 - a) * 12;
      g.save(); g.globalAlpha = a;
      if (i) { g.fillStyle = C.rule; g.fillRect(38, y - 6, w - 76, 1); }
      g.beginPath(); g.arc(46, y + 20, 6, 0, Math.PI * 2); g.fillStyle = r.isNew ? C.amber : C.purple; g.fill();
      text(g, r.name, 64, y + 18, { size: 19, weight: 600, color: C.indigo });
      text(g, r.sub, 64, y + 40, { size: 15, color: C.muted });
      if (r.isNew) { rrect(g, w - 100, y + 6, 58, 26, 13); g.fillStyle = C.amber; g.fill(); label(g, 'New', w - 71, y + 24, { color: C.indigo, size: 12, align: 'center', track: 1.8 }); }
      else label(g, 'Known', w - 42, y + 24, { color: C.muted, size: 11, align: 'right', track: 1.6 });
      g.restore();
    });
    if (!rows.length) text(g, 'Walk a lap to find trip hazards.', 38, hy + 80, { size: 17, color: C.muted });

    // trip warning banner: slides in, holds steady, slides out
    const bn = window_(t, WARN, T.detour[0] + 1.2, 0.45, 0.5);
    if (bn > 0) {
      const by = lerp(-110, 58, easeOut(bn));
      g.save(); g.shadowColor = 'rgba(43,45,92,0.25)'; g.shadowBlur = 24; g.shadowOffsetY = 8;
      rrect(g, 14, by, w - 28, 92, 24); g.fillStyle = C.amber; g.fill(); g.restore();
      g.beginPath(); g.arc(52, by + 46, 20, 0, Math.PI * 2); g.fillStyle = hexA(C.indigo, 0.12); g.fill();
      text(g, '!', 52, by + 55, { size: 26, weight: 700, color: C.indigo, align: 'center' });
      text(g, 'Trip warning', 86, by + 40, { size: 22, weight: 600, color: C.indigo });
      text(g, 'Laundry basket ahead · 0.9 m', 86, by + 68, { size: 17, color: C.indigo });
    }
    tabBar(g, w, h, 'Map');
  };
}

// ---------- frame ----------
const BEATS = [
  { a: 3.2, b: 8.8, label: '01 · Walk', title: 'Every step sweeps the room', sub: 'Sonar on the toe pings 20 times a second.' },
  { a: 8.8, b: 14.6, label: '02 · Map', title: 'The relay draws it in 3D', sub: 'Each echo lands in a 5 cm voxel map. No cameras.' },
  { a: 14.6, b: 18.6, label: '03 · Save normal', title: 'This is how the room should look', sub: 'One tap saves the baseline.', color: C.tealLight },
  { a: 18.6, b: WARN, label: '04 · Something changed', title: 'Life happens', sub: 'A laundry basket lands in the lane.', color: C.amber },
  { a: WARN, b: 25.2, label: '05 · Warn', title: 'The shoe buzzes before the trip', sub: 'Two buzzes and an amber banner, 0.9 m out.', color: C.amber },
  { a: 25.2, b: T.end + 0.4, label: '06 · New object', title: 'It knows what changed', sub: 'Flagged NEW against the saved baseline.', color: C.amber },
];
const STEPS = [
  { name: 'Walk', a: 3.2, b: 8.8 }, { name: 'Map', a: 8.8, b: 14.6 }, { name: 'Save normal', a: 14.6, b: 18.6, color: C.tealLight },
  { name: 'Change', a: 18.6, b: WARN, color: C.amber }, { name: 'Warn', a: WARN, b: 25.2, color: C.amber }, { name: 'New object', a: 25.2, b: T.end, color: C.amber },
];

function render(t) {
  stage(ctx);
  drawRoom(t);
  drawPath(t);
  drawPoints(t);
  drawBasket(t);
  drawShoe(t);

  // live counters, bottom-left of the stage
  const n = POINTS.findIndex((p) => p.t > t), count = n < 0 ? POINTS.length : n;
  const ca = seg(t, 3.4, 4.2) * (1 - seg(t, T.end, T.end + 0.6));
  label(ctx, 'Echo points', 96, 846, { alpha: ca, size: 14 });
  text(ctx, count.toLocaleString('en-US'), 96, 906, { size: 56, weight: 600, alpha: ca });
  label(ctx, 'Steps', 330, 846, { alpha: ca, size: 14 });
  text(ctx, String(FOOT.filter((f) => f.t <= t).length), 330, 906, { size: 56, weight: 600, alpha: ca });

  phone(ctx, 1352, 84, 452, 920, mapScreen(t));
  label(ctx, 'iPhone · caregiver app', 1578, 1040, { align: 'center', size: 13, alpha: 0.7 });

  caption(ctx, BEATS, t);
  progress(ctx, STEPS, t, { w: 1160, alpha: seg(t, 3.0, 3.6) * (1 - seg(t, T.end, T.end + 0.6)) });

  card(ctx, 1 - seg(t, 2.5, 3.3), { kicker: 'EchoStep by Lifeline · demo 1 of 2', title: 'Map the room', sub: 'Walk one lap. Watch the home appear.', draw: seg(t, 0.1, 1.5) });
  card(ctx, seg(t, T.end, T.end + 0.9), { kicker: 'EchoStep by Lifeline', title: 'Sees the trip first.', sub: 'A sensor pod on the shoe. A map on the phone.', draw: seg(t, T.end + 0.3, T.end + 1.8) });
}

boot(render, T.DUR);
