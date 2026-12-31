// Conformance tests of the rules geometry-file and marks-shapes (docs/spec/stdlib.md).
import { describe, expect, it } from "vitest";
import { type MtpModel, runtimeOf } from "../../src/elements.ts";
import { all, open } from "./accessibility/shared.ts";
import { live } from "./compile.ts";

const segment = (from: string, to: string) => `(rec (point from const@${from}) (point to const@${to}))`;
const X_AXIS = segment("[-5 0]", "[5 0]");
/** Numbers to compare, in lists, rounded to 9 places. */
const near = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e9) / 1e9 + 0 : Array.isArray(v) ? v.map(near) : v);

describe("rule geometry-file", () => {
  it.each<[string, string, unknown]>([
    ["point|none", `(line-meet ${X_AXIS} ${segment("[2 1]", "[2 3]")})`, [2, 0]],
    ["point|none", `(line-meet ${X_AXIS} ${segment("[0 1]", "[1 1]")})`, null],
    ["point|none", `(projection [9 4] ${X_AXIS})`, [9, 0]],
    ["point|none", `(projection [9 4] ${segment("[1 1]", "[1 1]")})`, null],
    ["point|none", `(nearest-point-on-segment [9 4] ${X_AXIS})`, [5, 0]],
    ["point|none", `(nearest-point-on-segment [2 4] ${X_AXIS})`, [2, 0]],
    ["point|none", "(. (angle-bisector [4 0] [0 0] [0 9]) 'to')", [Math.sqrt(8), Math.sqrt(8)]],
    ["point|none", "(. (angle-bisector [4 0] [0 0] [-4 0]) 'to')", null],
    ["list[point]|none", `(line-circle-meet ${X_AXIS} c)`, [[-2, 0], [2, 0]]],
    ["list[point]|none", `(line-circle-meet ${segment("[0 2]", "[1 2]")} c)`, [[0, 2], [0, 2]]],
    ["list[point]|none", `(line-circle-meet ${segment("[0 3]", "[1 3]")} c)`, []],
    ["list[point]|none", "(circle-meet c d)", [[1.5, Math.sqrt(1.75)], [1.5, -Math.sqrt(1.75)]]],
    ["list[point]|none", "(circle-meet c far)", []],
  ])("%s %s", (type, expr, expected) => {
    const names = ["line-meet", "projection", "nearest-point-on-segment", "angle-bisector", "line-circle-meet", "circle-meet"];
    const used = names.find((n) => expr.includes(`(${n} `))!;
    const [, v] = live(`(import geometry ${used}) (scene s (circle c (r 2)) (circle d (x 3) (r 2)) (circle far (x 30))) (${type} v ${expr})`);
    expect(near(v("v"))).toEqual(near(expected));
  });
});

/** What a canvas from -10 to 10 draws for a mark: the ends of each line, and its texts. */
function mark(names: string, shape: string) {
  const { model } = open(`(import marks ${names}) (scene s ${shape}) (canvas v (x -10) (y -10) (width 20) (height 20) s)`, "mtp-canvas v");
  const rt = runtimeOf(model as MtpModel)!;
  const lines = all("mtp-canvas svg line").map((l) => ["x1", "y1", "x2", "y2"].map((a) => near(Number(l.getAttribute(a)))) as number[]);
  return { rt, lines, texts: all("mtp-canvas svg text").map((t) => t.textContent) };
}

describe("rule marks-shapes", () => {
  it("axes: the two axes, and no ticks without a number for them", () => {
    const { lines, texts } = mark("axes", "(axes_ (left -3) (right 5) (bottom -2) (top 4))");
    expect([lines, texts]).toEqual([[[-3, 0, 5, 0], [0, -2, 0, 4]], []]);
  });

  it("axes: a tick at every multiple of ticks but 0, with its number", () => {
    const { lines, texts } = mark("axes", "(axes_ (left -3) (right 5) (bottom -2) (top 4) (ticks 2))");
    expect(lines.length).toBe(2 + 3 + 3);
    expect(texts.map(Number)).toEqual([-2, 2, 4, -2, 2, 4]);
    // Each tick is 8 pixels long, in a group of fixed size.
    expect(lines.slice(2).every(([a, b, c, d]) => Math.hypot(c! - a!, d! - b!) === 8)).toBe(true);
    expect(all("mtp-canvas svg [data-mtp-fixed-size]").length).toBe(6);
  });

  it("axes: a number is written with no .0 and with no digits of its rounding", () => {
    const whole = mark("axes", "(axes_ (left 0) (right 5) (bottom 0) (top 1) (ticks 2))");
    expect(whole.texts).toEqual(["2", "4"]);
    const tenths = mark("axes", "(axes_ (left 0) (right 0.5) (bottom 0) (top 0.05) (ticks 0.1))");
    expect(tenths.texts).toEqual(["0.1", "0.2", "0.3", "0.4", "0.5"]);
  });

  it("axes: no tick past an end, and one at an end that is a multiple of ticks", () => {
    const past = mark("axes", "(axes_ (left -1.8) (right 2.9) (bottom 0) (top 1.8) (ticks 1))");
    expect(past.texts.map(Number)).toEqual([-1, 1, 2, 1]);
    const tenths = mark("axes", "(axes_ (left -0.3) (right 0.7) (bottom -0.6) (top 0.3) (ticks 0.1))");
    expect(tenths.texts.map(Number)).toEqual([-0.3, -0.2, -0.1, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, -0.6, -0.5, -0.4, -0.3, -0.2, -0.1, 0.1, 0.2, 0.3]);
  });

  it("axes: no numbers when numbers is false, and heads when arrows is true", () => {
    const { lines, texts } = mark("axes", "(axes_ (ticks 5) (numbers false) (arrows true))");
    expect([lines.length >= 2 + 8, texts]).toEqual([true, []]);
    const { rt } = mark("axes", "(axes_ (arrows true))");
    const heads = rt.objects.flatMap((o, i) => (o.kind === "line" ? [rt.value(i, "head-end"), rt.value(i, "head-start")] : []));
    expect(heads).toEqual(["dart", null, "dart", null]);
  });

  it("grid: a line at every multiple of step, inside the box", () => {
    const { rt, lines } = mark("grid", "(grid_ (left -3) (right 5) (bottom -1) (top 4) (step 2))");
    expect(lines).toEqual([
      ...[-2, 0, 2, 4].map((x) => [x, -1, x, 4]),
      ...[0, 2, 4].map((y) => [-3, y, 5, y]),
    ]);
    const line = rt.objects.findIndex((o) => o.kind === "line");
    expect([rt.value(line, "stroke-opacity"), rt.value(line, "stroke-width")]).toEqual([0.25, 1]);
  });

  it("grid: a line at an end that is a multiple of step up to its rounding", () => {
    const { lines } = mark("grid", "(grid_ (left -0.3) (right 0.7) (bottom -0.6) (top 0.3) (step 0.1))");
    expect(lines.length).toBe(11 + 10);
  });

  it("angle-mark: an arc, and its label 12 pixels outside its middle", () => {
    const { rt, texts } = mark("angle-mark", "(angle-mark_ (from 10) (to 70) (r 20) (label 'a') (pos [2 1]))");
    const arc = rt.objects.findIndex((o) => o.kind === "arc");
    expect(["r", "from", "to", "stroke-width"].map((a) => rt.value(arc, a))).toEqual([20, 10, 70, 1.5]);
    const text = rt.objects.findIndex((o) => o.kind === "text");
    const [x, y] = [rt.value(text, "x"), rt.value(text, "y")] as [number, number];
    expect(near([Math.hypot(x, y), (Math.atan2(y, x) * 180) / Math.PI])).toEqual([32, 40]);
    expect(texts).toEqual(["a"]);
    expect(rt.exists(rt.objects.findIndex((o) => o.kind === "polyline"))).toBe(false);
  });

  it("angle-mark: a square for 90 degrees", () => {
    const { rt } = mark("angle-mark", "(angle-mark_ (from 0) (to 90) (r 20))");
    const corner = rt.objects.findIndex((o) => o.kind === "polyline");
    expect(near(rt.value(corner, "points"))).toEqual([[14, 0], [14, 14], [0, 14]]);
    expect(rt.exists(rt.objects.findIndex((o) => o.kind === "arc"))).toBe(false);
  });

  it("measure: a line with a bar at each end, and its label 6 pixels above the middle", () => {
    const { rt } = mark("measure", "(measure_ (from [1 2]) (to [5 4]) (label '4'))");
    const line = rt.objects.findIndex((o) => o.kind === "line");
    expect(["from", "to", "head-start", "head-end", "stroke-width"].map((a) => rt.value(line, a))).toEqual([[1, 2], [5, 4], "bar", "bar", 1.5]);
    const group = rt.objects.findIndex((o) => o.kind === "group");
    const text = rt.objects.findIndex((o) => o.kind === "text");
    expect([rt.value(group, "shift-x"), rt.value(group, "shift-y"), rt.value(text, "x"), rt.value(text, "y")]).toEqual([3, 3, 0, 6]);
    expect(rt.value(text, "valign")).toBe("bottom");
  });

  it.each(["axes", "grid", "angle-mark", "measure"])("%s: in the color stroke, and in ink without one", (name) => {
    const colors = (shape: string) => {
      const { rt } = mark(`${name}) (import style ink) (color other ink`, shape);
      const ids = rt.objects.flatMap((o, i) => (["line", "arc", "polyline"].includes(o.kind) && rt.exists(i) ? [i] : []));
      return [new Set(ids.map((i) => JSON.stringify(rt.value(i, "stroke")))), JSON.stringify(rt.value(rt.id("other")))] as const;
    };
    const [without, ink] = colors(`(${name}_)`);
    expect([...without]).toEqual([ink]);
    const [given] = colors(`(${name}_ (stroke #'ff0000'))`);
    expect([given.size, given.has(ink)]).toEqual([1, false]);
  });
});
