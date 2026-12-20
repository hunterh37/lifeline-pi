// Person obfuscation for the camera view. The raw camera frame is only ever read here; what
// leaves this module is one of two renderings:
//
//   "pixelated"  the whole frame reduced to a coarse grid, the tracked person's head covered by
//                a solid block, skeleton drawn on top
//   "skeleton"   no camera pixels at all: skeleton on a plain background
//
// Fail closed: the whole frame is pixelated, not just the detected person, so a missed detection
// cannot leak a sharp image. When no pose is found in a frame (so no head block can be placed)
// the grid drops to a much coarser one.
//
// This is obfuscation, not anonymization: body shape, clothing colors and the room survive
// pixelation. Use "skeleton" when that matters.

export type ObfuscationMode = "pixelated" | "skeleton";

/** Grid cells across the frame width when a pose was found / when it was not. */
export const GRID_COLS = 40;
export const GRID_COLS_NO_POSE = 16;

export const N_LANDMARKS = 33;
/** Values per landmark in the flat arrays used across the Studio: x, y, z, visibility. */
export const LM_STRIDE = 4;

export const LANDMARK_NAMES = [
  "nose", "left_eye_inner", "left_eye", "left_eye_outer", "right_eye_inner", "right_eye", "right_eye_outer",
  "left_ear", "right_ear", "mouth_left", "mouth_right", "left_shoulder", "right_shoulder", "left_elbow",
  "right_elbow", "left_wrist", "right_wrist", "left_pinky", "right_pinky", "left_index", "right_index",
  "left_thumb", "right_thumb", "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle",
  "left_heel", "right_heel", "left_foot_index", "right_foot_index",
] as const;

/** Body connections (face landmarks 0-10 are never drawn). */
export const BODY_CONNECTIONS: [number, number][] = [
  [11, 12], [11, 23], [12, 24], [23, 24],
  [11, 13], [13, 15], [15, 17], [15, 19], [15, 21], [17, 19],
  [12, 14], [14, 16], [16, 18], [16, 20], [16, 22], [18, 20],
  [23, 25], [25, 27], [27, 29], [29, 31], [27, 31],
  [24, 26], [26, 28], [28, 30], [30, 32], [28, 32],
];

export interface Box { x: number; y: number; w: number; h: number }

const px = (lm: Float32Array, i: number, w: number, h: number): [number, number] =>
  [lm[i * LM_STRIDE] * w, lm[i * LM_STRIDE + 1] * h];

const dist = (a: [number, number], b: [number, number]) => Math.hypot(a[0] - b[0], a[1] - b[1]);

/** Rectangle (pixels) that covers the head. Deliberately generous: it takes the largest of
 *  several size cues so a turned or foreshortened head is still covered, and is clamped to the
 *  frame. */
export function headBox(lm: Float32Array, w: number, h: number): Box {
  let cx = 0, cy = 0, minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  for (let i = 0; i <= 10; i++) {
    const [x, y] = px(lm, i, w, h);
    cx += x; cy += y;
    minX = Math.min(minX, x); maxX = Math.max(maxX, x);
    minY = Math.min(minY, y); maxY = Math.max(maxY, y);
  }
  cx /= 11; cy /= 11;
  const ears = dist(px(lm, 7, w, h), px(lm, 8, w, h));
  const shoulders = dist(px(lm, 11, w, h), px(lm, 12, w, h));
  const midShoulder: [number, number] = [(px(lm, 11, w, h)[0] + px(lm, 12, w, h)[0]) / 2, (px(lm, 11, w, h)[1] + px(lm, 12, w, h)[1]) / 2];
  const midHip: [number, number] = [(px(lm, 23, w, h)[0] + px(lm, 24, w, h)[0]) / 2, (px(lm, 23, w, h)[1] + px(lm, 24, w, h)[1]) / 2];
  const torso = dist(midShoulder, midHip);
  // half-size of the block
  const r = Math.max(0.9 * ears, 0.45 * shoulders, 0.3 * torso, 0.04 * Math.hypot(w, h),
    (maxX - minX) * 0.9, (maxY - minY) * 0.9);
  const x0 = Math.max(0, Math.min(cx - r, minX - 0.25 * r));
  const y0 = Math.max(0, Math.min(cy - 1.25 * r, minY - 0.25 * r));
  const x1 = Math.min(w, Math.max(cx + r, maxX + 0.25 * r));
  const y1 = Math.min(h, Math.max(cy + r, maxY + 0.25 * r));
  return { x: x0, y: y0, w: Math.max(0, x1 - x0), h: Math.max(0, y1 - y0) };
}

export function gridSize(w: number, h: number, poseFound: boolean): { cols: number; rows: number } {
  const cols = poseFound ? GRID_COLS : GRID_COLS_NO_POSE;
  return { cols, rows: Math.max(1, Math.round((cols * h) / w)) };
}

type Ctx = CanvasRenderingContext2D;

export interface Palette { left: string; right: string; mid: string; cover: string; backdrop: string }
// Steady brand: purple = the person's left side, amber = right side.
export const PALETTE: Palette = { left: "#a99be6", right: "#e8a317", mid: "#f3f2f9", cover: "#1b1c3a", backdrop: "#14152b" };

function drawSkeleton(ctx: Ctx, lm: Float32Array, w: number, h: number, pal: Palette) {
  const lw = Math.max(2, w / 240);
  ctx.lineCap = "round";
  const seg = (a: number, b: number, color: string, width: number) => {
    const [x0, y0] = px(lm, a, w, h), [x1, y1] = px(lm, b, w, h);
    ctx.strokeStyle = color; ctx.lineWidth = width;
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
  };
  for (const [a, b] of BODY_CONNECTIONS) seg(a, b, "#000000", lw * 2.2);          // dark outline for contrast
  for (const [a, b] of BODY_CONNECTIONS) {
    const bothLeft = a % 2 === 1 && b % 2 === 1, bothRight = a % 2 === 0 && b % 2 === 0;
    seg(a, b, bothLeft ? pal.left : bothRight ? pal.right : pal.mid, lw);
  }
  for (let i = 11; i < N_LANDMARKS; i++) {
    const [x, y] = px(lm, i, w, h);
    ctx.fillStyle = "#000000"; ctx.beginPath(); ctx.arc(x, y, lw * 1.6, 0, 2 * Math.PI); ctx.fill();
    ctx.fillStyle = i % 2 === 1 ? pal.left : pal.right; ctx.beginPath(); ctx.arc(x, y, lw, 0, 2 * Math.PI); ctx.fill();
  }
}

/** Draws one obfuscated frame onto `out`. `tiny` is a scratch canvas used for the pixel grid.
 *  `lm` is the flat landmark array for this frame, or null when no pose was found. */
export function drawObfuscated(
  out: Ctx, tiny: HTMLCanvasElement, source: CanvasImageSource, lm: Float32Array | null,
  mode: ObfuscationMode, pal: Palette = PALETTE,
) {
  const w = out.canvas.width, h = out.canvas.height;
  if (mode === "skeleton") {
    out.fillStyle = pal.backdrop;
    out.fillRect(0, 0, w, h);
  } else {
    const { cols, rows } = gridSize(w, h, lm !== null);
    if (tiny.width !== cols || tiny.height !== rows) { tiny.width = cols; tiny.height = rows; }
    const t = tiny.getContext("2d")!;
    t.imageSmoothingEnabled = true;
    t.drawImage(source, 0, 0, cols, rows);
    out.imageSmoothingEnabled = false;
    out.drawImage(tiny, 0, 0, cols, rows, 0, 0, w, h);
  }
  if (!lm) return;
  const hb = headBox(lm, w, h);
  if (mode === "pixelated") {
    out.fillStyle = pal.cover;
    out.fillRect(hb.x, hb.y, hb.w, hb.h);
  }
  drawSkeleton(out, lm, w, h, pal);
  // head marker: where the head is, with no facial detail
  out.strokeStyle = pal.mid; out.lineWidth = Math.max(2, w / 240);
  out.beginPath();
  out.ellipse(hb.x + hb.w / 2, hb.y + hb.h / 2, hb.w * 0.32, hb.h * 0.36, 0, 0, 2 * Math.PI);
  out.stroke();
}
