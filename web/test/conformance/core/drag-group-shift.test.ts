// Conformance tests of the rule drag-group-shift (docs/spec/core.md).
import { describe, expect, it } from "vitest";
import { drag, group } from "./shared.ts";

describe("rule drag-group-shift: a group is dragged by its shift", () => {
  it("a group", () => {
    const v = drag(group("", "on-drag g g.shift"), "c", [1, 0], [3, 1]);
    expect(v("g", "translate")).toEqual([2, 1]);
    expect([v("g", "shift-x"), v("g", "shift-y")]).toEqual([2, 1]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a fixed-size group", () => {
    const v = drag(group("(fixed-size true)", "on-drag g g.shift"), "c", [1, 0], [3, 1]);
    expect(v("g", "translate")).toEqual([2, 1]);
    expect([v("g", "shift-x"), v("g", "shift-y")]).toEqual([2, 1]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a move of the group's shift", () => {
    const v = drag(group("", "on-drag g (as pointer) (move g.shift (to pointer) (duration 0))"), "c", [1, 0], [3, 1]);
    expect(v("g", "translate")).toEqual([2, 1]);
    expect([v("g", "shift-x"), v("g", "shift-y")]).toEqual([2, 1]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });
});
