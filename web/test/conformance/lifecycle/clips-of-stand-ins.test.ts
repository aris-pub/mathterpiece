// Conformance tests of the rules stand-in-values (docs/spec/lifecycle.md) and clips (docs/spec/scene.md):
// where each stand-in and each other member of a group is cut off while an on-show or an on-hide moves
// the group. test/browser/clips.test.ts tests the same with the pixels that a browser draws.
import { describe, expect, it } from "vitest";
import { type MtpCanvas, runtimeOf } from "../../../src/elements.ts";
import { el, input, open, pass } from "../accessibility/shared.ts";

type Point = [number, number];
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
function drawn(e: Element): { at: Point[]; clips: Point[][] } {
  const clips: Point[][] = [];
  for (let up: Element = e; up.tagName !== "svg"; up = up.parentElement!) {
    for (let path = pathOf(up); path !== null; path = pathOf(path)) {
      const shape = path.firstElementChild!;
      clips.push(points(shape).map((p) => inScene(up, through(transformOf(shape), p))));
    }
  }
  return { at: points(e).map((p) => inScene(e, p)), clips };
}

const round = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e5) / 1e5 + 0 : Array.isArray(v) ? v.map(round) : v);

function figure(source: string, ...elements: string[]) {
  const o = open(source, "mtp-canvas v", ...elements);
  const rt = runtimeOf(o.model)!;
  const parts = (name: string) => [...el("mtp-canvas").querySelectorAll(`[data-mtp-id="${rt.id(name)}"]`)];
  return { ...o, rt, parts, clips: (name: string) => round(parts(name).map((e) => drawn(e).clips)[0]) };
}

const FADE = (name: string, a = 0, b = 1) => `(move ${name}.drawn (from ${a}) (to ${b}) (duration 1)) (move ${name}.opacity (from ${a}) (to ${b}) (duration 1))`;

const WINDOW = "(clip (rect wN (width 4) (height 2)))";
// Members that are drawn in different ways: one with no frame, one with a stroke, one with a frame of
// its own, a line with a head and a text.
const MEMBERS =
  "(circle aN (r 3)) (rect bN (width 6) (stroke #'black')) (circle cN (x 1) (r 2) (rotate 30) (scale-x 2) (shift [0.5 1]))" +
  " (line dN (from [-3 0]) (to [3 1]) (stroke #'black') (head-end 'dart')) (text tN 'word' (x 1) (y 0.5))";
const NAMES = ["aN", "bN", "cN", "dN", "tN"];
const FRAME = "(shift [1 2]) (rotate 30) (scale-x 2) (scale-y 0.5)";

/** A shape N with a clip, the source of its on-show, the movement of the group, and its members. */
const CASES: [string, { shape: string; source?: string; moves: string; names?: string[] }][] = [
  ["a group", { shape: `(group N ${WINDOW} ${MEMBERS})`, moves: "(move N.shift-x (from -2.5) (to 0.5) (duration 1))" }],
  [
    "a turned and scaled group",
    { shape: `(group N ${FRAME} ${WINDOW} ${MEMBERS})`, moves: "(move N.rotate (from -40) (to 30) (duration 1)) (move N.scale-x (to 0.7) (duration 1)) (move N.shift (from [4 -1]) (to [1 2]) (duration 1)) (move cN.rotate (to 100) (duration 1))" },
  ],
  [
    "a clip with a frame of its own",
    { shape: `(group N ${FRAME} (clip (rect wN (width 4) (height 2) (rotate 20) (shift [0.5 1]))) ${MEMBERS})`, moves: "(move N.shift-y (from 3) (to 2) (duration 1))" },
  ],
  ["a clip that is a circle", { shape: `(group N (clip (circle wN (r 1.5) (x 0.5))) ${MEMBERS})`, moves: "(move N.shift-x (from 3) (to 1) (duration 1))" }],
  ["a clip that is an ellipse", { shape: `(group N (clip (ellipse wN (rx 1.5) (ry 1))) ${MEMBERS})`, moves: "(move N.shift-x (from 3) (to 1) (duration 1))" }],
  ["a clip that is a triangle", { shape: `(group N (clip (triangle wN (a [-1 0]) (b [2 0]) (c [0 2]))) ${MEMBERS})`, moves: "(move N.shift-x (from 3) (to 1) (duration 1))" }],
  [
    "a group in a group, with a clip each, the outer one moved",
    { shape: `(group N ${FRAME} ${WINDOW} (group hN (shift [1 0]) (rotate 10) (clip (circle uN (r 1.5))) ${MEMBERS}))`, moves: "(move N.shift-x (from -2.5) (to 1) (duration 1))" },
  ],
  [
    "a group in a group, with a clip each, both moved",
    {
      shape: `(group N ${FRAME} ${WINDOW} (group hN (shift [1 0]) (rotate 10) (clip (circle uN (r 1.5))) ${MEMBERS}))`,
      moves: "(move N.shift-x (from -2.5) (to 1) (duration 1)) (move N.rotate (to 80) (duration 1)) (move hN.scale-y (from 0.2) (to 1.5) (duration 1)) (move hN.rotate (from 90) (to 10) (duration 1))",
    },
  ],
  [
    "a group in a group, with a clip each, the inner one shown and moved",
    {
      shape: `(group N ${FRAME} ${WINDOW} (group hN (shift [1 0]) (rotate 10) (clip (circle uN (r 1.5))) ${MEMBERS}))`,
      source: "hN",
      moves: "(move hN.shift-x (from -2.5) (to 0.5) (duration 1)) (move hN.rotate (from 90) (to 10) (duration 1))",
    },
  ],
  ["a group with a clip in a group with none", { shape: `(group N ${FRAME} (group hN (rotate 10) ${WINDOW} ${MEMBERS}))`, moves: "(move N.rotate (from 90) (to 30) (duration 1))" }],
  ["a group with no clip in a group with one", { shape: `(group N ${WINDOW} (group hN (rotate 10) ${MEMBERS}))`, moves: "(move N.rotate (from 90) (to 30) (duration 1)) (move hN.rotate (from 45) (to 10) (duration 1))" }],
  [
    "a shape declared with a motif",
    { shape: `(dot N (x 1) (rotate 30) ${WINDOW})`, moves: "(move N.x (from -3) (to 1) (duration 1)) (move N.shift-y (from 1) (to 2) (duration 1)) (move N.rotate (to 0) (duration 1))", names: ["N.p", "N.q"] },
  ],
  ["a row", { shape: `(row N (gap 0.5) (rotate 10) (clip (rect wN (width 6) (height 1.5))) (circle aN) (rect bN (width 2)) (circle cN))`, moves: "(move N.shift-x (from -2.5) (to 1) (duration 1))", names: ["aN", "bN", "cN"] }],
  ["a group of a fixed size", { shape: `(group N (fixed-size true) (clip (rect wN (width 40) (height 20))) ${MEMBERS})`, moves: "(move N.shift-x (from -2.5) (to 1) (duration 1)) (move N.rotate (from 90) (to 30) (duration 1))" }],
  ["a group of a fixed size in a group with a clip", { shape: `(group N ${WINDOW} (group hN (shift [1 0]) (fixed-size true) ${MEMBERS}))`, moves: "(move N.shift-x (from -2.5) (to 1) (duration 1))" }],
];

describe("rules stand-in-values and clips: an on-show and an on-hide cut off a stand-in as a button does", () => {
  for (const [name, { shape, source, moves, names }] of CASES) {
    for (const kind of ["on-show", "on-hide"] as const) {
      it(`${kind}: ${name}`, () => {
        const as = (s: string, n: string) => s.replace(/N(?![a-z])/g, n);
        const from = source ?? "N";
        const [a, b] = kind === "on-show" ? [0, 1] : [1, 0];
        const f = figure(
          `(motif dot () (circle p (r 3)) (circle q (x 1) (r 2) (rotate 30) (shift [0.5 1]))) (bool on ${kind === "on-hide"})
(scene s (circle z) ${as(shape, "g")} ${as(shape, "e")})
(canvas v (x -10) (y -10) (width 20) (height 20) z e (when on g) (${kind} ${as(from, "g")} (at-once ${FADE(as(from, "g"), a, b)} ${as(moves, "g")})))
(button b (at-once (wait 1) ${as(moves, "e")}))`,
          "mtp-button b",
        );
        f.rt.write(f.rt.id("on"), null, kind === "on-show");
        input("mtp-button", "button").click();
        for (const step of [0, 0.2, 0.3, 0.25, 0.2]) {
          if (step > 0) pass(step);
          for (const n of names ?? NAMES) {
            const like = drawn(f.parts(as(n, "e")).find((e) => e.tagName !== "g")!);
            const parts = f.parts(as(n, "g"));
            expect(parts.length, `${n} is drawn`).toBeGreaterThan(0);
            for (const part of parts) {
              const got = drawn(part);
              expect(got.clips.length, `the clips of ${n}`).toBeGreaterThan(0);
              expect([n, round(got.clips)]).toEqual([n, round(like.clips)]);
              if (!part.hasAttribute("data-mtp-outline")) expect([n, round(got.at)]).toEqual([n, round(like.at)]);
            }
          }
        }
        pass(0.5);
        if (kind === "on-show") {
          for (const n of names ?? NAMES) expect(f.parts(as(n, "g")).map((e) => drawn(e).clips.length)).toEqual(f.parts(as(n, "e")).map((e) => drawn(e).clips.length));
          expect(el("mtp-canvas").querySelectorAll("[data-mtp-stand-in]").length).toBe(0);
        }
      });
    }
  }
});

describe("rule stand-in-values: the members of one group at different places", () => {
  // The window goes from -1 to 1 in both directions, so its corners are [-1 -1], [1 -1] and [-1 1].
  const at = (x: number) => [[x - 1, -1], [x + 1, -1], [x - 1, 1]];
  const G = "(group g (clip (rect w (width 2) (height 2))) (circle a (r 3)) (circle|none c (r 3)))";
  const SLIDE = "(move g.shift-x (from -4) (to 0) (duration 1))";
  const BOX = "(canvas v (x -10) (y -10) (width 20) (height 20)";

  it("a member with no stand-in is cut off where the scene has the clip", () => {
    const f = figure(`(bool on false) (scene s ${G} (exists-when c on)) ${BOX} g (on-show g (at-once ${FADE("g")} ${SLIDE})))`);
    const before = f.parts("a");
    f.rt.write(f.rt.id("on"), null, true);
    pass(0.5);
    expect(f.clips("c")).toEqual([at(-2)]);
    // A reader may be dragging the member, so its element stays the same one.
    expect(f.parts("a")[0]).toBe(before[0]);
    expect(f.parts("a").map((e) => e.hasAttribute("data-mtp-stand-in"))).toEqual([false]);
    expect(f.clips("a")).toEqual([at(0)]);
    pass(0.6);
    expect([f.clips("c"), f.clips("a")]).toEqual([[at(0)], [at(0)]]);
    // Once no stand-in is moved, the group itself is cut off again, and a shape that did not change
    // is not cut off twice.
    expect(f.parts("a").map((e) => e.hasAttribute("clip-path"))).toEqual([false]);
  });

  it("a member with an on-show of its own, which does not move the group, is cut off where the scene has the clip", () => {
    const own = `(on-show a (at-once ${FADE("a")} (move a.x (from 2) (to 0) (duration 1))))`;
    const f = figure(`(bool on false) (scene s ${G} (exists-when c true)) ${BOX} (when on g) (on-show g (at-once ${FADE("g")} ${SLIDE})) ${own})`);
    f.rt.write(f.rt.id("on"), null, true);
    pass(0.5);
    expect([f.clips("c"), f.clips("a")]).toEqual([[at(-2)], [at(0)]]);
    expect(round(drawn(f.parts("a")[0]!).at[0])).toEqual([1, 0]);
  });

  it("a group with a clip of its own and no stand-in in it is cut off where the scene has both clips", () => {
    const f = figure(
      `(bool on false) (scene s (group g (clip (rect w (width 2) (height 2))) (group h (rotate 90) (clip (circle u (r 1.5) (x 1))) (circle a (r 3))) (circle|none c (r 3))) (exists-when c on))
${BOX} g (on-show g (at-once ${FADE("g")} ${SLIDE})))`,
    );
    f.rt.write(f.rt.id("on"), null, true);
    pass(0.5);
    expect(f.clips("c")).toEqual([at(-2)]);
    // The order of the two clips does not matter, since a shape is drawn only inside both.
    const both = f.clips("a") as Point[][];
    expect(both.length).toBe(2);
    expect(both).toContainEqual(at(0));
    expect(both).toContainEqual([[0, 1], [0, 2.5], [-1.5, 1]]);
  });

  it("an on-hide that starts during the on-show moves the clip on from where it is", () => {
    const f = figure(
      `(bool on false) (scene s ${G} (exists-when c true)) ${BOX} (when on g) (on-show g (at-once ${FADE("g")} ${SLIDE}))
(on-hide g (at-once (move g.drawn (to 0) (duration 1)) (move g.opacity (to 0) (duration 1)) (move g.shift-x (to -4) (duration 1)))))`,
    );
    f.rt.write(f.rt.id("on"), null, true);
    pass(0.5);
    f.rt.write(f.rt.id("on"), null, false);
    expect(f.clips("a")).toEqual([at(-2)]);
    pass(0.5);
    expect(f.clips("a")).toEqual([at(-3)]);
  });

  it("a member that appears later is cut off as the group is for its own stand-in", () => {
    const f = figure(`(bool on false) (bool later false) (scene s ${G} (exists-when c later)) ${BOX} (when on g) (on-show g (at-once ${FADE("g")} ${SLIDE})))`);
    f.rt.write(f.rt.id("on"), null, true);
    pass(0.5);
    f.rt.write(f.rt.id("later"), null, true);
    pass(0.25);
    expect([f.clips("a"), f.clips("c")]).toEqual([[at(-1)], [at(-3)]]);
  });

  it("the clip that a writer changes during the on-show changes for each stand-in", () => {
    const f = figure(`(bool on false) (scene s ${G} (exists-when c true)) ${BOX} (when on g) (on-show g (at-once ${FADE("g")} ${SLIDE})))`);
    f.rt.write(f.rt.id("on"), null, true);
    pass(0.25);
    f.rt.write(f.rt.id("w"), "width", 4);
    f.rt.write(f.rt.id("g"), "shift-x", 1);
    pass(0.25);
    expect(f.clips("a")).toEqual([[[-3, -1], [1, -1], [-3, 1]]]);
  });

  it("an on-hide of a group that has stopped existing moves the clip that the group had", () => {
    const f = figure(
      `(bool on true) (real k 2 (>= 0)) (scene s (circle z) (group|none g (shift-x k) (clip (rect w (width k) (height 2))) (circle|none a (r 3))) (exists-when g on))
${BOX} s (on-hide g (at-once ${FADE("a", 1, 0)} (move g.shift-x (to -2) (duration 1)))))`,
    );
    f.rt.write(f.rt.id("on"), null, false);
    f.rt.write(f.rt.id("k"), null, 6);
    pass(0.5);
    expect(f.clips("a")).toEqual([at(0)]);
  });

  it("no clip path on the page changes its id, since Safari goes on drawing with one that does", () => {
    // The outer clip is where the scene has it until the frame of the inner group has moved.
    const f = figure(
      `(bool on true) (scene s (circle z) (group g (clip (rect w (width 2) (height 2))) (group h (clip (circle u (r 1.5))) (circle a (r 3)) (circle c (r 2) (rotate 30)))))
${BOX} z (when on g) (on-hide g (at-once ${FADE("g", 1, 0)} (move g.shift-x (to -2) (duration 1)) (move h.shift-x (to -2) (duration 1)))))`,
    );
    const ids = new Map<Element, string>();
    const seen = new Set<string>();
    f.rt.write(f.rt.id("on"), null, false);
    for (let k = 0; k < 10; k++) {
      for (const path of el("mtp-canvas").querySelectorAll("clipPath")) {
        expect(path.id).toBe(ids.get(path) ?? path.id);
        ids.set(path, path.id);
        seen.add(path.id);
      }
      pass(0.1);
    }
    expect(seen.size).toBeGreaterThan(4);
  });

  it("the box of the group is the one of the scene, and the stand-ins take no press", () => {
    const f = figure(`(bool on false) (scene s ${G} (exists-when c true)) (list[point] box {(top g) (right g)}) ${BOX} (when on g) (on-show g (at-once ${FADE("g")} ${SLIDE})))`);
    const before = f.value("box");
    f.rt.write(f.rt.id("on"), null, true);
    pass(0.5);
    expect(f.value("box")).toEqual(before);
    expect(before).toEqual([[0, 1], [1, 0]]);
    expect(f.parts("a").every((e) => e.getAttribute("pointer-events") === "none")).toBe(true);
    expect((el("mtp-canvas") as MtpCanvas).drawnAs(f.rt.id("g"), "shift-x")).toBe(0);
  });
});
