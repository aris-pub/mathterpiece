// The smallest box, with sides along the axes, around the geometry of a shape after a transform
// (docs/spec/scene.md, rule shape-box). The strokes and the heads are left out.
import { inner, sweep } from "./arc.ts";
import { apply } from "./builtins.ts";
import { type Frac, type Part, addFractions, frac, lessFraction, movedRight, multiplyFractions, subtractFractions } from "./correct.ts";
import { curveBox } from "./curve.ts";

/** A box as [left, bottom, right, top]. */
export type Bounds = [number, number, number, number];
/** A box as Bounds, with exact sides. */
export type ExactBounds = [Frac, Frac, Frac, Frac];

/** What the geometry of a shape is made of: its points, or its sizes, each by its attribute. */
export interface Geometry {
  kind: string;
  points?: Record<string, number[] | number[][] | null>;
  sizes?: Record<string, number | null>;
}

/** The box around some points, or null for none. */
function aroundPoints(ps: number[][]): Bounds | null {
  if (ps.length === 0) return null;
  const xs = ps.map((p) => p[0]!);
  const ys = ps.map((p) => p[1]!);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

/** The box around some boxes, those that are null left out, or null when all are. */
export function union(boxes: (Bounds | null)[]): Bounds | null {
  return aroundPoints(boxes.flatMap((b) => (b === null ? [] : [b.slice(0, 2), b.slice(2)])));
}

/** Each side of a box moved into another: the part that they share, or, when they share none, a box
 * of no size at the nearest edge of the other. */
export function cutTo(box: Bounds, clip: Bounds): Bounds {
  return box.map((n, k) => Math.min(Math.max(n, clip[k % 2]!), clip[(k % 2) + 2]!)) as Bounds;
}

/** The box around an ellipse of radii rx and ry around the point c, all after the transform m. */
function ellipse(c: number[], rx: number, ry: number, m: number[]): Bounds {
  const [x, y] = apply(m, c) as [number, number];
  const w = Math.hypot(m[0]! * rx, m[2]! * ry);
  const h = Math.hypot(m[1]! * rx, m[3]! * ry);
  return [x - w, y - h, x + w, y + h];
}

/** The points of an arc that its box after the transform m goes through: its ends, and wherever it
 * turns back along x or along y. */
function arcPoints(c: number[], r: number, from: number, to: number, m: number[]): number[][] {
  const s = sweep(from, to);
  // Within one turn, since adding half a turn to a larger number may change nothing.
  const start = from % 360;
  const [lo, hi] = s > 0 ? [start, start + s] : [start + s, start];
  const angles = [lo, hi];
  for (const turn of [Math.atan2(m[2]!, m[0]!), Math.atan2(m[3]!, m[1]!)]) {
    const deg = (turn * 180) / Math.PI;
    for (let a = deg + 180 * Math.ceil((lo - deg) / 180); a <= hi; a += 180) angles.push(a);
  }
  // The four directions along the axes are exact when they are multiples of 90 degrees.
  return angles.map((deg) => {
    const t = (deg * Math.PI) / 180;
    const [cos, sin] = Number.isInteger(deg / 90) ? [Math.round(Math.cos(t)), Math.round(Math.sin(t))] : [Math.cos(t), Math.sin(t)];
    return apply(m, [c[0]! + r * cos, c[1]! + r * sin]);
  });
}

export function boundsOf(g: Geometry, m: number[]): Bounds | null {
  if (g.points) {
    const p = g.points;
    if (Object.values(p).some((v) => v === null || (v as unknown[]).includes(null))) return null;
    if (g.kind === "polyline" || g.kind === "polygon") return aroundPoints((p.points as number[][]).map((q) => apply(m, q)));
    if (g.kind !== "bezier") return aroundPoints(Object.values(p).map((q) => apply(m, q as number[])));
    const controls = (p.controls as number[][]).map((q) => apply(m, q));
    return curveBox(apply(m, p.from as number[]), controls, apply(m, p.to as number[])) as Bounds;
  }
  const s = g.sizes as Record<string, number>;
  if (Object.values(s).some((v) => v === null)) return null;
  const c = [s.x!, s.y!];
  switch (g.kind) {
    case "circle":
      return ellipse(c, s.r!, s.r!, m);
    case "ellipse":
      return ellipse(c, s.rx!, s.ry!, m);
    case "rect": {
      const [w, h] = [s.width! / 2, s.height! / 2];
      const round = s.rx! > 0 && s.ry! > 0;
      const [rx, ry] = round ? [Math.min(s.rx!, w), Math.min(s.ry!, h)] : [0, 0];
      const corners = [-1, 1].flatMap((i) => [-1, 1].map((j) => [c[0]! + i * (w - rx), c[1]! + j * (h - ry)]));
      return union(corners.map((p) => ellipse(p, rx, ry, m)));
    }
    case "arc":
    case "ring": {
      const radii = g.kind === "arc" ? [s.r!] : [s.r!, inner(s.r!, s.width!)];
      if (sweep(s.from!, s.to!) === 0) return null;
      return aroundPoints(radii.flatMap((r) => arcPoints(c, r, s.from!, s.to!, m)));
    }
    default: {
      const [x, y] = apply(m, c) as [number, number];
      return [x, y, x, y];
    }
  }
}

const smaller = (a: Frac, b: Frac): Frac => (lessFraction(b, a) ? b : a);
const larger = (a: Frac, b: Frac): Frac => (lessFraction(a, b) ? b : a);
export const half = (a: Frac): Frac => multiplyFractions(a, [1n, 2n]);

/** The exact box around the geometry of a shape before its frame, or null when it has none. A curve,
 * an arc and a ring have no box of fractions. */
export function exactBoundsOf(g: Geometry): ExactBounds | null {
  // Each side is a coordinate of one of the points.
  if (g.points) return (boundsOf(g, [1, 0, 0, 1, 0, 0])?.map(frac) as ExactBounds | undefined) ?? null;
  const s = g.sizes as Record<string, number>;
  if (Object.values(s).some((v) => v === null)) return null;
  const [w, h] = g.kind === "rect" ? [half(frac(s.width!)), half(frac(s.height!))] : [frac(s.r ?? s.rx ?? 0), frac(s.r ?? s.ry ?? 0)];
  const [x, y] = [frac(s.x!), frac(s.y!)];
  return [subtractFractions(x, w), subtractFractions(y, h), addFractions(x, w), addFractions(y, h)];
}

/** As union does, for exact boxes. */
export function exactUnion(boxes: (ExactBounds | null)[]): ExactBounds | null {
  let out: ExactBounds | null = null;
  for (const b of boxes) {
    if (b === null) continue;
    out = out === null ? b : [smaller(out[0], b[0]), smaller(out[1], b[1]), larger(out[2], b[2]), larger(out[3], b[3])];
  }
  return out;
}

/** As cutTo does, for exact boxes. */
export function exactCutTo(box: ExactBounds, clip: ExactBounds): ExactBounds {
  return box.map((n, k) => smaller(larger(n, clip[k % 2]!), clip[(k % 2) + 2]!)) as ExactBounds;
}

/** An exact box after some parts, each turn of which is by a multiple of 90 degrees. */
export function exactlyMoved([l, b, r, t]: ExactBounds, parts: Part[]): ExactBounds {
  const [[x, y], [u, v]] = [movedRight(parts, [l, b]), movedRight(parts, [r, t])];
  return [smaller(x, u), smaller(y, v), larger(x, u), larger(y, v)];
}
