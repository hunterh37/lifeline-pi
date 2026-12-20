import { describe, expect, it } from "vitest";
import { BODY_CONNECTIONS, gridSize, headBox, LANDMARK_NAMES, LM_STRIDE, N_LANDMARKS } from "../camera/obfuscate";

/** Landmarks for an upright person: head centre (hx, hy), given head half-width, as fractions. */
function person(hx: number, hy: number, half: number): Float32Array {
  const lm = new Float32Array(N_LANDMARKS * LM_STRIDE);
  const set = (i: number, x: number, y: number) => { lm[i * LM_STRIDE] = x; lm[i * LM_STRIDE + 1] = y; lm[i * LM_STRIDE + 3] = 1; };
  set(0, hx, hy);                                              // nose
  for (const i of [1, 2, 3]) set(i, hx + half * 0.4, hy - half * 0.3);
  for (const i of [4, 5, 6]) set(i, hx - half * 0.4, hy - half * 0.3);
  set(7, hx + half, hy); set(8, hx - half, hy);                // ears
  set(9, hx + half * 0.3, hy + half * 0.5); set(10, hx - half * 0.3, hy + half * 0.5);
  set(11, hx + half * 2.2, hy + half * 2.5); set(12, hx - half * 2.2, hy + half * 2.5);   // shoulders
  set(23, hx + half * 1.5, hy + half * 9); set(24, hx - half * 1.5, hy + half * 9);       // hips
  return lm;
}

describe("head cover", () => {
  it("covers every face landmark with margin, for small and large heads", () => {
    for (const half of [0.01, 0.04, 0.15]) {
      const lm = person(0.5, 0.3, half);
      const b = headBox(lm, 640, 480);
      for (let i = 0; i <= 10; i++) {
        const x = lm[i * LM_STRIDE] * 640, y = lm[i * LM_STRIDE + 1] * 480;
        expect(x).toBeGreaterThanOrEqual(b.x);
        expect(x).toBeLessThanOrEqual(b.x + b.w);
        expect(y).toBeGreaterThanOrEqual(b.y);
        expect(y).toBeLessThanOrEqual(b.y + b.h);
      }
      const earSpan = 2 * half * 640;
      expect(b.w).toBeGreaterThanOrEqual(earSpan * 1.5);      // wider than ear to ear
      expect(b.h).toBeGreaterThanOrEqual(earSpan * 1.5);      // and tall enough for forehead and chin
    }
  });

  it("never gets smaller than a floor and stays inside the frame", () => {
    const tiny = headBox(person(0.5, 0.5, 0.0005), 640, 480);
    expect(tiny.w).toBeGreaterThanOrEqual(0.08 * Math.hypot(640, 480) - 1e-6);
    const edge = headBox(person(0.01, 0.01, 0.1), 640, 480);
    expect(edge.x).toBe(0);
    expect(edge.y).toBe(0);
    expect(edge.x + edge.w).toBeLessThanOrEqual(640);
    expect(edge.y + edge.h).toBeLessThanOrEqual(480);
  });

  it("still covers a head seen in profile (ears on top of each other)", () => {
    const lm = person(0.5, 0.3, 0.05);
    lm[7 * LM_STRIDE] = lm[8 * LM_STRIDE] = 0.5;               // both ears at the same x
    const b = headBox(lm, 640, 480);
    expect(b.w).toBeGreaterThanOrEqual(0.05 * 2 * 640);        // shoulder / torso cues keep it wide
  });
});

describe("pixel grid", () => {
  it("is coarse, and much coarser when no pose was found", () => {
    expect(gridSize(640, 480, true)).toEqual({ cols: 40, rows: 30 });
    expect(gridSize(640, 480, false)).toEqual({ cols: 16, rows: 12 });
    expect(gridSize(1280, 720, true)).toEqual({ cols: 40, rows: 23 });
  });
});

describe("skeleton", () => {
  it("draws body landmarks only, never the face points", () => {
    expect(LANDMARK_NAMES).toHaveLength(N_LANDMARKS);
    for (const [a, b] of BODY_CONNECTIONS) {
      expect(a).toBeGreaterThanOrEqual(11);
      expect(b).toBeGreaterThanOrEqual(11);
      expect(b).toBeLessThan(N_LANDMARKS);
    }
  });
});
