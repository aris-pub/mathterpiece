// Conformance tests of the rule drag-group-shift (docs/spec/core.md).
import { describe, expect, it } from "vitest";
import { Drags } from "../../../src/drag.ts";
import { live } from "../compile.ts";
import { drag, group } from "./shared.ts";

const row = (listener: string) =>
  `(scene s (row g (circle c (x 1) (r 1)) (circle d (r 1))))\n(canvas v s (${listener}))`;
const column = (listener: string) =>
  `(scene s (column g (circle c (x 1) (r 1)) (circle d (r 1))))\n(canvas v s (${listener}))`;

describe("rule drag-group-shift: a group is dragged by its shift", () => {
  it("a group", () => {
    const v = drag(group("", "on-drag g g.shift"), "c", [1, 0], [3, 1]);
    expect(v("g", "shift")).toEqual([2, 1]);
    expect([v("g", "shift-x"), v("g", "shift-y")]).toEqual([2, 1]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a fixed-size group", () => {
    const v = drag(group("(fixed-size true)", "on-drag g g.shift"), "c", [1, 0], [3, 1]);
    expect(v("g", "shift")).toEqual([2, 1]);
    expect([v("g", "shift-x"), v("g", "shift-y")]).toEqual([2, 1]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a move of the group's shift", () => {
    const v = drag(group("", "on-drag g (as pointer) (move g.shift (to pointer) (duration 0))"), "c", [1, 0], [3, 1]);
    expect(v("g", "shift")).toEqual([2, 1]);
    expect([v("g", "shift-x"), v("g", "shift-y")]).toEqual([2, 1]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a group by moves of its shift-x and its shift-y", () => {
    const moves = "(move g.shift-x (to (. p 0)) (duration 0)) (move g.shift-y (to (. p 1)) (duration 0))";
    const v = drag(group("", `on-drag g (as p) (in-order ${moves})`), "c", [1, 0], [3, 1]);
    expect(v("g", "shift")).toEqual([2, 1]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a group by its shift-x", () => {
    const v = drag(group("", "on-drag g g.shift-x"), "c", [1, 0], [3, 1]);
    expect(v("g", "shift")).toEqual([2, 0]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a group by its shift-y", () => {
    const v = drag(group("", "on-drag g g.shift-y"), "c", [1, 0], [3, 1]);
    expect(v("g", "shift")).toEqual([0, 1]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a fixed-size group by its shift-x", () => {
    const v = drag(group("(fixed-size true)", "on-drag g g.shift-x"), "c", [1, 0], [3, 1]);
    expect(v("g", "shift")).toEqual([2, 0]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a fixed-size group by its shift-y", () => {
    const v = drag(group("(fixed-size true)", "on-drag g g.shift-y"), "c", [1, 0], [3, 1]);
    expect(v("g", "shift")).toEqual([0, 1]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a drag of a group's shift-x writes its shift-x", () => {
    const [rt] = live(group("", "on-drag g g.shift-x"));
    const drags = new Drags(rt);
    expect(drags.grab(rt.id("c"), [1, 0])).toBe(true);
    const before = rt.value(rt.id("g"), "shift-y");
    drags.move([3, 1]);
    expect([rt.value(rt.id("g"), "shift-x"), rt.value(rt.id("g"), "shift-y")]).toEqual([2, before]);
  });

  for (const [name, make] of [
    ["a row", row],
    ["a column", column],
  ] as const) {
    it(`${name} by its shift`, () => {
      const v = drag(make("on-drag g g.shift"), "c", [1, 0], [3, 1]);
      expect(v("g", "shift")).toEqual([2, 1]);
    });

    it(`${name} by its shift-x`, () => {
      const v = drag(make("on-drag g g.shift-x"), "c", [1, 0], [3, 1]);
      expect(v("g", "shift")).toEqual([2, 0]);
    });

    it(`${name} by its shift-y`, () => {
      const v = drag(make("on-drag g g.shift-y"), "c", [1, 0], [3, 1]);
      expect(v("g", "shift")).toEqual([0, 1]);
    });
  }
});
