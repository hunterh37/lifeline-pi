// Render the demo scenes to MP4: steps window.renderFrame(t) frame by frame in headless Chromium and
// pipes PNGs into ffmpeg (H.264, yuv420p, faststart). Also writes a poster JPG per video.
//   node scripts/record.mjs                 both videos
//   node scripts/record.mjs map             one video
//   node scripts/record.mjs map --still 21  one PNG at t=21 s into media/frames/ (for checking a frame)
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { extname, join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const FPS = 30;
const VIDEOS = { map: { out: 'echostep-map-the-room', poster: 22.2 }, sos: { out: 'lifeline-help-fast', poster: 17.0 } };
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css' };

const args = process.argv.slice(2);
const still = args.includes('--still') ? parseFloat(args[args.indexOf('--still') + 1]) : null;
const names = args.filter((a) => VIDEOS[a]);
const todo = names.length ? names : Object.keys(VIDEOS);

const server = createServer(async (req, res) => {
  try {
    const p = join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
    res.writeHead(200, { 'content-type': TYPES[extname(p)] || 'application/octet-stream' });
    res.end(await readFile(p));
  } catch { res.writeHead(404); res.end(); }
}).listen(0);
const base = `http://127.0.0.1:${server.address().port}`;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
page.on('pageerror', (e) => console.error('page error:', e.message));
await mkdir(join(ROOT, 'media/frames'), { recursive: true });

async function frame(t) {
  await page.evaluate((tt) => window.renderFrame(tt), t);
  return page.locator('#c').screenshot({ type: 'png' });
}

for (const name of todo) {
  await page.goto(`${base}/scenes/${name}.html`);
  await page.waitForFunction(() => window.READY === true);
  if (still !== null) {
    const f = join(ROOT, `media/frames/${name}-${still}.png`);
    await writeFile(f, await frame(still)); console.log(f); continue;
  }
  const dur = await page.evaluate(() => window.DURATION);
  const out = join(ROOT, `media/${VIDEOS[name].out}.mp4`);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const n = Math.round(dur * FPS);
  for (let i = 0; i < n; i++) {
    const buf = await frame(i / FPS);
    if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
    if (i % 150 === 0) console.log(`${name}: ${i}/${n}`);
  }
  ff.stdin.end();
  await new Promise((r, j) => ff.on('close', (c) => (c ? j(new Error(`ffmpeg ${c}`)) : r())));
  await writeFile(join(ROOT, `media/${VIDEOS[name].out}.jpg`), await page.locator('#c').screenshot({ type: 'jpeg', quality: 88 }).then(async () => {
    await page.evaluate((tt) => window.renderFrame(tt), VIDEOS[name].poster);
    return page.locator('#c').screenshot({ type: 'jpeg', quality: 88 });
  }));
  console.log('wrote', out);
}
await browser.close();
server.close();
