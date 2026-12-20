// Copies the MediaPipe vision WebAssembly runtime out of node_modules into public/mediapipe/wasm
// so the Studio serves it itself (no CDN). Runs automatically before `npm run dev` and
// `npm run build`. The copies are git-ignored; the pose model in public/models is committed.
import { copyFileSync, existsSync, mkdirSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const src = join(root, "node_modules", "@mediapipe", "tasks-vision", "wasm");
const dst = join(root, "public", "mediapipe", "wasm");
const files = ["vision_wasm_internal.js", "vision_wasm_internal.wasm"];

if (!existsSync(src)) {
  console.error("copy-mediapipe-wasm: @mediapipe/tasks-vision is not installed. Run `npm install` first.");
  process.exit(1);
}
mkdirSync(dst, { recursive: true });
let copied = 0;
for (const f of files) {
  const from = join(src, f), to = join(dst, f);
  if (existsSync(to) && statSync(to).size === statSync(from).size) continue;
  copyFileSync(from, to);
  copied++;
}
console.log(`copy-mediapipe-wasm: ${copied ? `copied ${copied} file(s)` : "up to date"}`);
