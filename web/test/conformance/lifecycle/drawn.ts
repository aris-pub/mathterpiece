// Where the elements that a canvas draws are in the scene, for the tests of docs/spec/lifecycle.md.
import { el } from "../accessibility/shared.ts";

export type Point = [number, number];
type Matrix = [number, number, number, number, number, number];

const numbers = (s: string): number[] => (s.match(/-?[\d.]+(e-?\d+)?/g) ?? []).map(Number);
const transformOf = (e: Element): Matrix => numbers(e.getAttribute("transform") ?? "matrix(1 0 0 1 0 0)") as Matrix;
const through = ([a, b, c, d, x, y]: Matrix, [px, py]: Point): Point => [a * px + c * py + x, b * px + d * py + y];

/** Points of a drawn shape, in its own coordinates. */
function points(e: Element): Point[] {
  const n = (k: string) => Number(e.getAttribute(k) ?? 0);
  if (e.tagName === "circle") return [[n("cx"), n("cy")], [n("cx") + n("r"), n("cy")], [n("cx"), n("cy") + n("r")]];
  if (e.tagName === "ellipse") return [[n("cx"), n("cy")], [n("cx") + n("rx"), n("cy")], [n("cx"), n("cy") + n("ry")]];
  if (e.tagName === "rect") return [[n("x"), n("y")], [n("x") + n("width"), n("y")], [n("x"), n("y") + n("height")]];
  if (e.tagName === "line") return [[n("x1"), n("y1")], [n("x2"), n("y2")]];
  if (e.tagName === "polygon") {
    const p = numbers(e.getAttribute("points")!);
    return p.flatMap((x, k) => (k % 2 ? [] : [[x, p[k + 1]!] as Point]));
  }
  return [[0, 0], [1, 0], [0, 1]];
}

/** A point in the coordinates inside an element, in those of the scene, which the first group of the
 * canvas turns into those of the SVG. */
function inScene(e: Element, p: Point): Point {
  for (let up: Element = e; up.parentElement!.tagName !== "svg"; up = up.parentElement!) p = through(transformOf(up), p);
  return p;
}

const pathOf = (e: Element): Element | null => {
  const id = /^url\(#(.+)\)$/.exec(e.getAttribute("clip-path") ?? "")?.[1];
  return id === undefined ? null : el("mtp-canvas").querySelector(`clipPath[id="${id}"]`);
};

/** Where a drawn element is in the scene, and the clips that cut it off, the nearest first. */
export function drawn(e: Element): { at: Point[]; clips: Point[][] } {
  const clips: Point[][] = [];
  for (let up: Element = e; up.tagName !== "svg"; up = up.parentElement!) {
    for (let path = pathOf(up); path !== null; path = pathOf(path)) {
      const shape = path.firstElementChild!;
      clips.push(points(shape).map((p) => inScene(up, through(transformOf(shape), p))));
    }
  }
  return { at: points(e).map((p) => inScene(e, p)), clips };
}
