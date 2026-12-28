// Conformance tests of the rules members, shape-box, positions, rows-and-columns, clips and
// fixed-size-groups (docs/spec/scene.md). test/drawn.test.ts, test/heads.test.ts,
// test/clip.test.ts and test/fixed-size.test.ts test how each shape is drawn.
import { describe, expect, it } from "vitest";
import type { Runtime } from "../../../src/runtime.ts";
import { all, open } from "../accessibility/shared.ts";
import { live } from "../compile.ts";

const near = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e6) / 1e6 + 0 : Array.isArray(v) ? v.map(near) : v);

/** The box of a shape after every frame but that of the scene, as [left, bottom, right, top]. */
const box = (rt: Runtime, name: string) => near(rt.shownBox([rt.id(name)], () => null));

describe("rule members", () => {
  it("each member is drawn over the members before it", () => {
    open("(scene s (circle a) (group g (rect b) (circle c)) (rect d)) (canvas v s)", "mtp-canvas v");
    expect(all("mtp-canvas svg circle, mtp-canvas svg rect, mtp-canvas svg path").map((e) => e.tagName)).toEqual(["circle", "rect", "circle", "rect"]);
  });

  it("are read by their name, and as a list", () => {
    const [, v] = live("(scene s (group g (circle a (r 3)) (circle b (r 5)))) (real x g.b.r) (int n g.members.length) (list[real] rs g.r)");
    expect([v("x"), v("n"), v("rs")]).toEqual([5, 2, [3, 5]]);
  });
});

describe("rule shape-box", () => {
  it.each<[string, number[]]>([
    ["(circle c (pos [1 2]) (r 3) (stroke-width 40))", [-2, -1, 4, 5]],
    ["(rect c (pos [1 2]) (width 4) (height 2))", [-1, 1, 3, 3]],
    ["(rect c (width 2) (height 2) (rotate 45))", [-Math.SQRT2, -Math.SQRT2, Math.SQRT2, Math.SQRT2]],
    ["(ellipse c (rx 3) (ry 1) (rotate 90))", [-1, -3, 1, 3]],
    ["(line c (from [0 1]) (to [4 -1]) (head-end 'dart'))", [0, -1, 4, 1]],
    ["(arc c (r 2) (from 0) (to 90))", [0, 0, 2, 2]],
    ["(group c (shift [10 0]) (circle_ (r 1)) (circle_ (x 4) (r 1)))", [9, -1, 15, 1]],
  ])("%s", (shape, expected) => {
    const [rt] = live(`(scene s ${shape})`);
    expect(box(rt, "c")).toEqual(near(expected));
  });
});

describe("rule positions", () => {
  it.each<[string, number[], string, unknown]>([
    ["(line c (from [0 0]) (to [4 2]))", [2, 1], "from", [10, 0]],
    ["(triangle c (a [0 0]) (b [3 0]) (c [0 3]))", [1, 1], "a", [10, 0]],
    ["(polyline c (points {[0 0] [2 0] [4 6]}))", [2, 2], "points", [[10, 0], [12, 0], [14, 6]]],
    ["(polygon c (points {}))", [0, 0], "points", []],
    ["(bezier c (from [0 0]) (to [4 0]) (controls {[1 4] [3 4]}))", [2, 2], "to", [14, 0]],
  ])("%s", (shape, at, attr, moved) => {
    const [rt] = live(`(scene s ${shape})`);
    const c = rt.id("c");
    expect([rt.value(c, "x"), rt.value(c, "y")]).toEqual(at);
    rt.write(c, "x", at[0]! + 10);
    expect(near(rt.value(c, attr))).toEqual(moved);
    if (moved instanceof Array && moved.length > 0) expect([rt.value(c, "x"), rt.value(c, "y")]).toEqual([at[0]! + 10, at[1]]);
  });
});

describe("rule rows-and-columns", () => {
  const MEMBERS = "(rect a (pos [5 5]) (width 4) (height 6)) (circle|none b (r 1)) (exists-when b on) (rect c (width 2) (height 2))";

  it.each<[string, Record<string, number[]>]>([
    ["(row g (gap 1) (align 'middle')", { a: [3, 2, 7, 8], b: [8, 4, 10, 6], c: [11, 4, 13, 6] }],
    ["(row g (gap 1) (align 'top')", { a: [3, 2, 7, 8], b: [8, 6, 10, 8], c: [11, 6, 13, 8] }],
    ["(row g (gap 0) (align 'bottom')", { a: [3, 2, 7, 8], b: [7, 2, 9, 4], c: [9, 2, 11, 4] }],
    ["(column g (gap 1) (align 'middle')", { a: [3, 2, 7, 8], b: [4, -1, 6, 1], c: [4, -4, 6, -2] }],
    ["(column g (gap 1) (align 'left')", { a: [3, 2, 7, 8], b: [3, -1, 5, 1], c: [3, -4, 5, -2] }],
  ])("%s", (head, boxes) => {
    const [rt] = live(`(bool on true) (scene s ${head} ${MEMBERS}))`);
    for (const [name, expected] of Object.entries(boxes)) expect([name, box(rt, name)]).toEqual([name, expected]);
  });

  it("a member that does not exist takes no space", () => {
    const [rt] = live(`(bool on true) (scene s (row g (gap 1) (align 'middle') ${MEMBERS}))`);
    rt.write(rt.id("on"), null, false);
    expect(box(rt, "c")).toEqual([8, 4, 10, 6]);
  });

  it("follows the size of a member, and applies after the frame of each", () => {
    const [rt] = live("(real w 2 (>= 0)) (scene s (row g (gap 1) (align 'middle') (rect a (width w) (height 2)) (rect b (width 2) (height 4) (rotate 90))))");
    expect(box(rt, "b")).toEqual([2, -1, 6, 1]);
    rt.write(rt.id("w"), null, 6);
    expect(box(rt, "b")).toEqual([4, -1, 8, 1]);
  });
});

describe("rule clips", () => {
  it("the shape of a clip is read and written to like any other, and is not a member", () => {
    const [rt, v] = live("(scene s (group g (clip (circle hole (r 2))) (rect a) (rect b))) (real d hole.r) (int n g.members.length)");
    expect([v("d"), v("n")]).toEqual([2, 2]);
    rt.write(rt.id("hole"), "r", 5);
    expect(v("d")).toBe(5);
  });
});

describe("rule fixed-size-groups", () => {
  it("one unit is one pixel, in canvases of every scale", () => {
    open("(scene s (group g (fixed-size true) (shift [1 1]) (rect a (width 30) (height 10)))) (canvas v (x 0) (y 0) (width 10) (height 10) s) (canvas w (x 0) (y 0) (width 1000) (height 1000) s)", "mtp-canvas v", "mtp-canvas w");
    // The page has no layout here, so each canvas is drawn at the same width in pixels.
    const scale = (name: string) => {
      const g = document.querySelector(`mtp-canvas[name=${name}] [data-mtp-fixed-size]`)!;
      const [a] = (g.getAttribute("transform") ?? "").match(/-?[\d.]+(e-?\d+)?/g)!.map(Number);
      return a! / Number(document.querySelector(`mtp-canvas[name=${name}] svg`)!.getAttribute("viewBox")!.split(" ")[2]);
    };
    expect(near(scale("v"))).toBe(near(scale("w")));
  });
});
