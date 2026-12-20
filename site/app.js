// EchoStep by Lifeline showcase: ambient waves, scroll reveals, the animated system diagram,
// an illustrative live Research Studio panel, and a stage mode for the projector.
// Seizure-safe: every motion is slow and continuous; nothing flashes. Respects prefers-reduced-motion.
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const C = { indigo: '#2B2D5C', purple: '#7A66C7', lilac: '#A99BE6', amber: '#E8A317', teal: '#2E8C80', tealL: '#3FB3A4', haze: '#F3F2F9', rule: '#DCDAEB', muted: '#6E6F8F', night: '#23244A' };
const rgba = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`; };
const frames = new Set();
const onFrame = (fn) => frames.add(fn);
let last = performance.now();
function tick(now) { const dt = Math.min(0.05, (now - last) / 1000); last = now; frames.forEach((f) => f(now / 1000, dt)); requestAnimationFrame(tick); }
requestAnimationFrame(tick);

function fitCanvas(cv) {
  const r = cv.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1);
  const w = Math.max(1, Math.round(r.width * d)), h = Math.max(1, Math.round(r.height * d));
  if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  return { w, h, d };
}
const visible = new WeakMap();
const io = new IntersectionObserver((es) => es.forEach((e) => visible.set(e.target, e.isIntersecting)), { threshold: 0 });

// ---------- ambient: slow settle waves + a faint field of sonar points ----------
function ambient(cv) {
  io.observe(cv);
  const pts = Array.from({ length: 160 }, (_, i) => ({ x: Math.random(), y: Math.random(), r: 0.6 + Math.random() * 1.6, p: Math.random() * 6.28, s: 0.02 + Math.random() * 0.04 }));
  onFrame((t) => {
    if (!visible.get(cv) && t > 1) return;
    const { w, h, d } = fitCanvas(cv), g = cv.getContext('2d');
    g.clearRect(0, 0, w, h);
    const T = REDUCED ? 0 : t;
    for (const p of pts) {
      const a = 0.18 + 0.22 * (0.5 + 0.5 * Math.sin(T * 0.4 + p.p));
      g.fillStyle = rgba(C.lilac, a);
      g.beginPath(); g.arc(((p.x + T * p.s * 0.1) % 1) * w, p.y * h, p.r * d, 0, 6.283); g.fill();
    }
    for (let k = 0; k < 5; k++) {
      const y0 = h * (0.62 + k * 0.07), amp = h * (0.16 - k * 0.02), ph = T * 0.25 + k * 0.9;
      g.beginPath();
      for (let i = 0; i <= 160; i++) {
        const u = i / 160, x = u * w;
        const y = y0 - amp * Math.exp(-2.6 * u) * Math.sin(2 * Math.PI * (2.2 * u) - ph);
        i ? g.lineTo(x, y) : g.moveTo(x, y);
      }
      g.strokeStyle = rgba(k === 0 ? C.lilac : k === 4 ? C.tealL : C.purple, 0.32 - k * 0.04);
      g.lineWidth = (2.2 - k * 0.3) * d; g.stroke();
    }
    // the teal rest dot where the waves settle
    g.fillStyle = rgba(C.tealL, 0.7); g.beginPath(); g.arc(w * 0.985, h * 0.62, 6 * d, 0, 6.283); g.fill();
  });
}
document.querySelectorAll('.ambient').forEach(ambient);

// ---------- reveal + active nav ----------
document.querySelectorAll('.scene-head, .two > *, .video-frame, .node, .flow, .studio, .research-points > div, .feature-grid > article, .close > *, .hero-inner > *')
  .forEach((el, i) => { el.classList.add('reveal'); el.style.transitionDelay = `${(i % 4) * 0.08}s`; });
const rio = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && e.target.classList.add('in')), { threshold: 0.12 });
document.querySelectorAll('.reveal').forEach((el) => rio.observe(el));
const sections = [...document.querySelectorAll('main > section')];
const navIO = new IntersectionObserver((es) => es.forEach((e) => {
  if (!e.isIntersecting) return;
  document.querySelectorAll('.nav-links a').forEach((a) => a.classList.toggle('on', a.getAttribute('href') === `#${e.target.id}`));
  const v = e.target.querySelector('video');
  if (v && document.body.classList.contains('stage')) { v.currentTime = 0; v.play().catch(() => {}); }
}), { threshold: 0.55 });
sections.forEach((s) => navIO.observe(s));

// ---------- system diagram: lines + packets ----------
(() => {
  const orch = document.getElementById('orch'), svg = document.getElementById('orchLines');
  if (!orch) return;
  io.observe(orch);
  const NS = 'http://www.w3.org/2000/svg';
  const node = (k) => orch.querySelector(`[data-node="${k}"]`);
  const LINKS = [
    { a: 'shoe', b: 'relay', label: 'Wi-Fi · USB', flows: [{ c: C.lilac, dir: 1, every: 0.45 }, { c: C.amber, dir: 1, every: 7, off: 2 }, { c: C.tealL, dir: -1, every: 7, off: 5.2 }] },
    { a: 'relay', b: 'phone', label: 'Push · WebSocket', flows: [{ c: C.lilac, dir: 1, every: 1.1 }, { c: C.amber, dir: 1, every: 7, off: 3 }, { c: C.tealL, dir: -1, every: 7, off: 4.4 }] },
    { a: 'relay', b: 'studio', label: 'WS /stream/live', flows: [{ c: C.lilac, dir: 1, every: 0.6 }] },
  ];
  let paths = [];
  function layout() {
    svg.innerHTML = '';
    const o = orch.getBoundingClientRect();
    const box = (k) => { const r = node(k).getBoundingClientRect(); return { l: r.left - o.left, r: r.right - o.left, t: r.top - o.top, b: r.bottom - o.top, cx: (r.left + r.right) / 2 - o.left, cy: (r.top + r.bottom) / 2 - o.top }; };
    paths = LINKS.map((L) => {
      const A = box(L.a), B = box(L.b);
      let d;
      if (L.b === 'studio') d = `M${A.cx} ${A.b} L${B.cx} ${B.t}`;
      else if (A.cx < B.cx) d = `M${A.r} ${A.cy} C${(A.r + B.l) / 2} ${A.cy} ${(A.r + B.l) / 2} ${B.cy} ${B.l} ${B.cy}`;
      else d = `M${A.l} ${A.cy} L${B.r} ${B.cy}`;
      const p = document.createElementNS(NS, 'path');
      p.setAttribute('d', d); p.setAttribute('fill', 'none'); p.setAttribute('stroke', rgba(C.lilac, 0.4)); p.setAttribute('stroke-width', '2'); p.setAttribute('stroke-dasharray', '2 9'); p.setAttribute('stroke-linecap', 'round');
      svg.appendChild(p);
      const len = p.getTotalLength(), mid = p.getPointAtLength(len / 2);
      const tx = document.createElementNS(NS, 'text');
      tx.textContent = L.label.toUpperCase();
      tx.setAttribute('x', mid.x + (L.b === 'studio' ? 14 : 0)); tx.setAttribute('y', mid.y + (L.b === 'studio' ? 4 : -16));
      tx.setAttribute('text-anchor', L.b === 'studio' ? 'start' : 'middle');
      tx.setAttribute('fill', '#C9C7E3'); tx.setAttribute('font-size', '11'); tx.setAttribute('font-weight', '600'); tx.setAttribute('letter-spacing', '2'); tx.setAttribute('font-family', 'Gill Sans, sans-serif');
      svg.appendChild(tx);
      const dots = [];
      for (const f of L.flows) {
        const n = f.every < 2 ? Math.ceil(2.2 / f.every) : 1;
        for (let i = 0; i < n; i++) {
          const c = document.createElementNS(NS, 'circle');
          const big = f.every >= 2;
          c.setAttribute('r', big ? 8 : 3.5); c.setAttribute('fill', f.c);
          if (big) c.setAttribute('style', `filter: drop-shadow(0 0 8px ${f.c})`);
          svg.appendChild(c);
          dots.push({ c, f, i });
        }
      }
      return { p, len, dots };
    });
  }
  layout();
  addEventListener('resize', layout);
  onFrame((t) => {
    if (!visible.get(orch)) return;
    for (const { p, len, dots } of paths) for (const { c, f, i } of dots) {
      let u;
      if (f.every < 2) u = ((t / 2.2) + i / Math.ceil(2.2 / f.every)) % 1;          // steady stream
      else { const k = ((t - (f.off || 0)) % f.every + f.every) % f.every; u = k < 1.4 ? k / 1.4 : -1; } // one event packet
      if (u < 0) { c.setAttribute('opacity', 0); continue; }
      const e = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
      const pt = p.getPointAtLength((f.dir > 0 ? e : 1 - e) * len);
      c.setAttribute('cx', pt.x); c.setAttribute('cy', pt.y);
      c.setAttribute('opacity', Math.min(1, Math.sin(Math.PI * u) * 2));
    }
  });
})();

// ---------- Research Studio: illustrative live session ----------
(() => {
  const acc = document.getElementById('plotAcc'), gyr = document.getElementById('plotGyro'), cam = document.getElementById('cam');
  if (!acc) return;
  const studio = document.querySelector('.studio'); io.observe(studio);
  // a scripted session, cycling: label id, seconds
  const SCRIPT = [['1', 'Stand', 3], ['2', 'Walk', 7], ['4', 'Sit down', 1.6], ['5', 'Sit', 3.5], ['1', 'Stand', 2], ['2', 'Walk', 5], ['q', 'Fall forward', 1.4], ['7', 'Lie', 3.5], ['1', 'Stand', 2], ['a', 'Device dropped', 1.3], ['8', 'Bend', 2.4]];
  const TOTAL = SCRIPT.reduce((s, x) => s + x[2], 0);
  const COLORS = { '1': C.muted, '2': C.purple, '4': C.indigo, '5': C.indigo, '7': C.indigo, '8': C.purple, q: C.amber, a: '#9A98B5' };
  function at(t) { let x = ((t % TOTAL) + TOTAL) % TOTAL; for (const s of SCRIPT) { if (x < s[2]) return { k: s[0], name: s[1], u: x / s[2], dur: s[2] }; x -= s[2]; } return { k: '1', name: 'Stand', u: 0, dur: 1 }; }
  // synthetic 100 Hz IMU for each activity (illustration only; real data comes from the relay)
  const noise = (t, s) => Math.sin(t * 91.7 + s) * 0.012 + Math.sin(t * 53.3 + s * 2) * 0.01;
  function imu(t) {
    const a = at(t), g = [0, 0, 1], w = [0, 0, 0];
    const ph = 2 * Math.PI * 1.8 * t;
    if (a.k === '2') { g[0] = 0.32 * Math.sin(ph) + 0.12 * Math.sin(2 * ph); g[1] = 0.1 * Math.sin(ph + 1); g[2] = 1 + 0.45 * Math.max(0, Math.sin(2 * ph)) - 0.15; w[1] = 160 * Math.sin(ph); w[2] = 25 * Math.sin(ph + 0.6); }
    else if (a.k === '4') { const s = Math.sin(Math.PI * a.u); g[0] = 0.4 * s; g[2] = 1 - 0.35 * s + (a.u > 0.75 && a.u < 0.85 ? 0.6 : 0); w[1] = -90 * s; }
    else if (a.k === '5') { g[0] = 0.5; g[2] = 0.86; }
    else if (a.k === '7') { g[0] = 0.98; g[2] = 0.1; }
    else if (a.k === '8') { const s = Math.sin(Math.PI * a.u); g[0] = 0.7 * s; g[2] = 1 - 0.3 * s; w[1] = 70 * Math.cos(Math.PI * a.u); }
    else if (a.k === 'q') { const u = a.u; if (u < 0.25) { g[2] = 1 - 3.6 * u; } else if (u < 0.36) { g[0] = 2.6; g[2] = 3.4; w[1] = 420; w[0] = -180; } else { g[0] = 0.95; g[2] = 0.2; } }
    else if (a.k === 'a') { const u = a.u; if (u < 0.3) { g[2] = 0.05; g[0] = 0.02; w[0] = 300 * u; } else if (u < 0.4) { g[2] = 4.2; g[1] = -1.6; w[2] = -380; } else { g[1] = 1; g[2] = 0.05; } }
    return [g[0] + noise(t, 1), g[1] + noise(t, 2), g[2] + noise(t, 3), w[0] + noise(t, 4) * 300, w[1] + noise(t, 5) * 300, w[2] + noise(t, 6) * 300];
  }
  const SERIES = ['#7A66C7', '#C98A0B', '#2E8C80'];
  function plot(cv, t, off, lo, hi) {
    const { w, h, d } = fitCanvas(cv), g = cv.getContext('2d');
    g.clearRect(0, 0, w, h);
    g.strokeStyle = '#E9E7F3'; g.lineWidth = 1 * d;
    for (let k = 0; k <= 4; k++) { const y = (k / 4) * h; g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
    const span = 5, n = 500;
    for (let s = 0; s < 3; s++) {
      g.beginPath();
      for (let i = 0; i <= n; i++) {
        const tt = t - span + (i / n) * span, v = imu(tt)[off + s];
        const x = (i / n) * w, y = h - ((Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * h;
        i ? g.lineTo(x, y) : g.moveTo(x, y);
      }
      g.strokeStyle = SERIES[s]; g.lineWidth = 1.6 * d; g.stroke();
    }
  }
  // camera: draw a small scene + figure at 40 x 30, upscale pixelated, cover the head, draw the skeleton sharp on top
  const low = document.createElement('canvas'); low.width = 40; low.height = 30;
  function pose(t) {
    const a = at(t), sw = Math.sin(2 * Math.PI * 0.9 * t);
    let hip = [0.5 + (a.k === '2' ? 0.18 * Math.sin(2 * Math.PI * t / 7) : 0), 0.58], lean = 0, down = 0, lie = 0;
    if (a.k === '4') down = 0.18 * a.u; if (a.k === '5') down = 0.18; if (a.k === '8') lean = 0.9 * Math.sin(Math.PI * a.u);
    if (a.k === 'q') { lean = Math.min(1.5, a.u * 3); down = Math.min(0.28, a.u * 0.5); }
    if (a.k === '7') lie = 1;
    hip = [hip[0], hip[1] + down];
    if (lie) return { hip: [0.5, 0.86], neck: [0.26, 0.84], head: [0.17, 0.83], knees: [[0.66, 0.87], [0.66, 0.85]], feet: [[0.82, 0.88], [0.82, 0.86]], hands: [[0.4, 0.88], [0.36, 0.8]] };
    const neck = [hip[0] + Math.sin(lean) * 0.26, hip[1] - Math.cos(lean) * 0.26];
    const head = [neck[0] + Math.sin(lean) * 0.08, neck[1] - Math.cos(lean) * 0.08];
    const step = a.k === '2' ? 0.07 * sw : 0, sit = a.k === '5' || a.k === '4' ? down / 0.18 : 0;
    const knees = [[hip[0] + step + 0.09 * sit, hip[1] + 0.15 - 0.06 * sit], [hip[0] - step + 0.07 * sit, hip[1] + 0.15 - 0.06 * sit]];
    const feet = [[knees[0][0] + step * 0.4, 0.9], [knees[1][0] - step * 0.4, 0.9]];
    const hands = [[neck[0] - 0.08 - step, neck[1] + 0.2], [neck[0] + 0.08 + step, neck[1] + 0.2]];
    return { hip, neck, head, knees, feet, hands };
  }
  function camera(t) {
    const g = low.getContext('2d'), p = pose(t);
    g.fillStyle = '#3A3B5E'; g.fillRect(0, 0, 40, 30);
    g.fillStyle = '#5A5A7A'; g.fillRect(0, 20, 40, 10);          // floor
    g.fillStyle = '#6B5E4E'; g.fillRect(28, 13, 9, 8);            // a chair
    g.fillStyle = '#4A4C78'; g.fillRect(3, 4, 8, 9);              // a window
    g.strokeStyle = '#9C8E86'; g.lineWidth = 3; g.lineCap = 'round';
    const L = (a, b) => { g.beginPath(); g.moveTo(a[0] * 40, a[1] * 30); g.lineTo(b[0] * 40, b[1] * 30); g.stroke(); };
    L(p.hip, p.neck); p.knees.forEach((k, i) => { L(p.hip, k); L(k, p.feet[i]); }); p.hands.forEach((h) => L(p.neck, h));
    const { w, h, d } = fitCanvas(cam), c = cam.getContext('2d');
    c.imageSmoothingEnabled = false; c.drawImage(low, 0, 0, w, h);
    // head block
    const hs = 0.13 * h;
    c.fillStyle = '#2B2D5C'; c.fillRect(p.head[0] * w - hs / 2, p.head[1] * h - hs / 2, hs, hs);
    // skeleton
    c.strokeStyle = '#3FB3A4'; c.lineWidth = 2.5 * d; c.lineCap = 'round';
    const S = (a, b) => { c.beginPath(); c.moveTo(a[0] * w, a[1] * h); c.lineTo(b[0] * w, b[1] * h); c.stroke(); };
    S(p.hip, p.neck); p.knees.forEach((k, i) => { S(p.hip, k); S(k, p.feet[i]); }); p.hands.forEach((hd) => S(p.neck, hd));
    c.fillStyle = '#fff';
    [p.hip, p.neck, ...p.knees, ...p.feet, ...p.hands].forEach(([x, y]) => { c.beginPath(); c.arc(x * w, y * h, 3 * d, 0, 6.283); c.fill(); });
    c.font = `600 ${11 * d}px Gill Sans, sans-serif`; c.fillStyle = 'rgba(255,255,255,.75)'; c.fillText('POSE · 1 PERSON', 10 * d, h - 10 * d);
  }
  const keys = [...document.querySelectorAll('#keys button')];
  const track = document.getElementById('labelTrack'), rec = document.getElementById('recClock'), rate = document.getElementById('qcRate'), rest = document.getElementById('qcRest');
  let lastKey = null, t0 = performance.now() / 1000;
  onFrame((now) => {
    if (!visible.get(studio)) return;
    const t = REDUCED ? 6 : now - t0;
    plot(acc, t, 0, -1.5, 4.5);
    plot(gyr, t, 3, -450, 450);
    camera(t);
    const a = at(t);
    if (a.k !== lastKey) { keys.forEach((b) => b.classList.toggle('on', b.dataset.k === a.k)); lastKey = a.k; }
    // label track: last 30 s, newest at the right
    const span = 30; let html = ''; let x = t - span;
    while (x < t) {
      const s = at(x), start = x - s.u * s.dur, end = Math.min(t, start + s.dur);
      const l = Math.max(0, (start - (t - span)) / span), r = (end - (t - span)) / span;
      html += `<i style="left:${(l * 100).toFixed(2)}%;width:calc(${((r - l) * 100).toFixed(2)}% - 2px);background:${COLORS[s.k] || C.purple}">${s.name}</i>`;
      x = end + 1e-3;
    }
    track.innerHTML = html;
    const sec = Math.floor(192 + t);
    rec.textContent = `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;
    if (Math.floor(t * 2) % 4 === 0) { rate.textContent = `${(99.9 + 0.2 * Math.abs(Math.sin(t))).toFixed(1)} Hz`; rest.textContent = a.k === '2' ? 'not still' : '1.00 g'; }
  });
})();

// ---------- stage mode (S), fullscreen (F), step with arrows / space ----------
(() => {
  const DWELL = { top: 12, problem: 14, map: 34, system: 16, help: 31, research: 22, features: 14, built: 16 };
  const btn = document.getElementById('stageBtn'), bar = document.querySelector('#stageProgress span');
  let on = false, idx = 0, start = 0;
  const current = () => { const y = scrollY + innerHeight / 2; return Math.max(0, sections.findIndex((s) => s.offsetTop <= y && s.offsetTop + s.offsetHeight > y)); };
  const go = (i) => { idx = (i + sections.length) % sections.length; sections[idx].scrollIntoView({ behavior: REDUCED ? 'auto' : 'smooth' }); start = performance.now() / 1000; };
  function set(v) { on = v; document.body.classList.toggle('stage', on); btn.textContent = on ? 'Stop stage' : 'Stage mode'; if (on) go(current()); }
  btn.addEventListener('click', () => set(!on));
  onFrame((now) => {
    if (!on) return;
    const dwell = DWELL[sections[idx].id] || 14, u = (now - start) / dwell;
    bar.style.width = `${Math.min(100, u * 100)}%`;
    if (u >= 1) go(idx + 1);
  });
  addEventListener('keydown', (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const k = e.key.toLowerCase();
    if (k === 's') set(!on);
    else if (k === 'f') (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {});
    else if (['arrowdown', 'arrowright', 'pagedown', ' '].includes(k)) { e.preventDefault(); go(current() + 1); }
    else if (['arrowup', 'arrowleft', 'pageup'].includes(k)) { e.preventDefault(); go(current() - 1); }
    else if (k === 'escape' && on) set(false);
  });
  if (new URLSearchParams(location.search).has('stage')) addEventListener('load', () => set(true));
})();
