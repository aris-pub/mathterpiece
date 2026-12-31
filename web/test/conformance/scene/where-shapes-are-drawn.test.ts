// Conformance tests of the rules coordinates, frames and positions (docs/spec/scene.md): the points
// at which each kind of shape is drawn, read from the SVG of a canvas with every transform applied.
import { describe, expect, it } from "vitest";
import { all, open } from "../accessibility/shared.ts";

type Matrix = number[];
const NONE: Matrix = [1, 0, 0, 1, 0, 0];
const numbers = (text: string | null): number[] => (text ?? "").match(/-?\d+(\.\d+)?(e-?\d+)?/g)?.map(Number) ?? [];
const after = ([a, b, c, d, e, f]: Matrix, [x, y]: number[]): number[] => [a! * x! + c! * y! + e!, b! * x! + d! * y! + f!];
const apply = (m: Matrix, n: Matrix): Matrix => {
  const [ox, oy] = after(m, [n[4]!, n[5]!]);
  const [ax, ay] = after(m, [n[0]!, n[1]!]);
  const [bx, by] = after(m, [n[2]!, n[3]!]);
  return [ax! - m[4]!, ay! - m[5]!, bx! - m[4]!, by! - m[5]!, ox!, oy!];
};

/** Points of an element in its own coordinates: a corner, an end or a point of its edge. */
function points(e: Element): number[][] {
  const at = (...names: string[]) => names.map((n) => Number(e.getAttribute(n)));
  switch (e.tagName) {
    case "circle": {
      const [x, y, r] = at("cx", "cy", "r");
      return [[x!, y!], [x! + r!, y!]];
    }
    case "ellipse": {
      const [x, y, rx, ry] = at("cx", "cy", "rx", "ry");
      return [[x! + rx!, y!], [x!, y! + ry!]];
    }
    case "rect": {
      const [x, y, w, h] = at("x", "y", "width", "height");
      return [[x!, y!], [x! + w!, y! + h!]];
    }
    case "line":
      return [at("x1", "y1"), at("x2", "y2")];
    // A text is drawn at the origin of its own coordinates, its letters toward x and up to -y.
    case "text":
      return [[0, 0], [1, 0], [0, -1]];
    case "path": {
      const d = numbers(e.getAttribute("d"));
      return [d.slice(0, 2), d.slice(-2)];
    }
    default: {
      const d = numbers(e.getAttribute("points"));
      return d.flatMap((_, i) => (i % 2 ? [] : [d.slice(i, i + 2)]));
    }
  }
}

/** The points of the last shape of a scene as a canvas draws them, with y up. */
function drawn(shape: string, frame: (shape: string) => string = (s) => s, item = "s"): number[][] {
  open(`(scene s ${frame(shape)}) (canvas v (x -50) (y -50) (width 100) (height 100) ${item})`, "mtp-canvas v");
  const e = all("mtp-canvas svg :is(circle, ellipse, rect, line, polyline, polygon, path, text)").at(-1)!;
  let m = NONE;
  for (let up: Element | null = e; up && up.tagName !== "svg"; up = up.parentElement) {
    if (up.hasAttribute("transform")) m = apply(numbers(up.getAttribute("transform")), m);
  }
  return points(e).map((p) => after(m, p).map((n, i) => Math.round(n * (i ? -1 : 1) * 1e6) / 1e6 + 0));
}

const SHAPES: [string, number[][]][] = [
  ["(circle c (pos [1 2]) (r 3))", [[1, 2], [4, 2]]],
  ["(ellipse c (pos [1 2]) (rx 1) (ry 2))", [[2, 2], [1, 4]]],
  ["(rect c (pos [1 2]) (width 4) (height 2))", [[-1, 1], [3, 3]]],
  ["(line c (from [0 1]) (to [4 5]))", [[0, 1], [4, 5]]],
  ["(triangle c (a [0 1]) (b [4 5]) (c [0 7]))", [[0, 1], [4, 5], [0, 7]]],
  ["(polyline c (points {[0 1] [2 3]}))", [[0, 1], [2, 3]]],
  ["(polygon c (points {[0 1] [2 3] [4 1]}))", [[0, 1], [2, 3], [4, 1]]],
  ["(bezier c (from [0 1]) (to [4 5]) (controls {[1 1]}))", [[0, 1], [4, 5]]],
  ["(arc c (pos [1 2]) (r 2) (from 0) (to 90))", [[3, 2], [1, 4]]],
  ["(ring c (pos [1 2]) (r 2) (width 1))", [[3, 2], [2, 2]]],
  // Its letters run toward x, upright.
  ["(text c 'hi' (pos [1 2]))", [[1, 2], [2, 2], [1, 3]]],
];

describe("rules coordinates and positions: where each shape is drawn", () => {
  it.each(SHAPES)("%s", (shape, expected) => {
    expect(drawn(shape)).toEqual(expected);
  });
});

describe("rule frames: where each shape is drawn after its frame and those of its group and its scene", () => {
  it.each(SHAPES)("%s", (shape, expected) => {
    // Its own frame: x twice as long, a quarter turn, then 1 to the right.
    const own = `${shape.slice(0, -1)} (scale-x 2) (rotate 90) (shift [1 0]))`;
    const turned = expected.map(([x, y]) => [-y! + 1, 2 * x!]);
    expect(drawn(own)).toEqual(turned);
    // Then the group: half as large, 10 up. Then the scene: a half turn.
    const inGroup = (s: string) => `(rotate 180) (group g (scale-x 0.5) (scale-y 0.5) (shift [0 10]) ${s})`;
    expect(drawn(own, inGroup)).toEqual(turned.map(([x, y]) => [-x! / 2 + 0, -y! / 2 - 10]));
  });
});

describe("rule frames: a canvas draws a shape at the same place, whichever of its items gives the shape", () => {
  const GROUPS: [string, (s: string) => string][] = [
    ["a group", (s) => `(group g (shift [5 1]) (rotate 90) (scale-x 2) ${s})`],
    ["a group in a group", (s) => `(group g (shift [5 1]) (group h (rotate 90) (scale-y 3) ${s}))`],
    ["a group in a scene with a frame", (s) => `(rotate 180) (group g (shift [5 1]) ${s})`],
    ["a fixed-size group", (s) => `(group g (shift [5 1]) (fixed-size true) ${s})`],
    ["a row", (s) => `(row g (shift [5 1]) (gap 2) (rect_ (width 4) (height 2)) ${s})`],
  ];
  it.each(GROUPS)("in %s", (_, group) => {
    const shape = "(line c (from [0 1]) (to [4 5]))";
    const whole = drawn(shape, group);
    expect(drawn(shape, group, "g")).toEqual(whole);
    expect(drawn(shape, group, "c")).toEqual(whole);
  });

  const page = (items: string) => open(`(real k 0) (scene s (group g (shift-x k) (clip (rect_ (width 4) (height 4))) (circle a) (circle b)) (circle c)) (canvas v (x -50) (y -50) (width 100) (height 100) ${items})`, "mtp-canvas v");

  it("the clip of the group cuts it off", () => {
    page("a");
    const g = all("mtp-canvas svg g[clip-path]");
    expect(g).toHaveLength(1);
    expect(g[0]!.querySelectorAll(":scope > circle")).toHaveLength(1);
    expect(all("mtp-canvas svg clipPath")).toHaveLength(1);
  });

  it("two items of one group, one after the other, share its element, and the order stays", () => {
    page("a b c");
    expect(all("mtp-canvas svg clipPath")).toHaveLength(1);
    page("a c b");
    const circles = all("mtp-canvas svg :not(clipPath) > circle").map((e) => Number(e.getAttribute("data-mtp-id")));
    expect(circles).toHaveLength(3);
    expect(circles[1]).toBeGreaterThan(circles[2]!);
  });

  it("the shape moves when the group moves", () => {
    const { write } = page("a");
    write("k", 7);
    const g = all("mtp-canvas svg g[clip-path]")[0]!;
    expect(numbers(g.getAttribute("transform")).slice(4)).toEqual([7, 0]);
  });
});
