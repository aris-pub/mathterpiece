// Moves of lists of numbers, points and colors (docs/spec/time.md, rules discrete-targets and
// list-ends), and lerp of lists (docs/spec/builtins.md, rule number-functions), worked out while
// drawing to the values that the compiler folds.
import { describe, expect, it } from "vitest";
import { Player } from "../src/player.ts";
import { load } from "./helpers.ts";

function setup(animation: string) {
  const rt = load("list-moves");
  return { p: new Player(rt, rt.objects[rt.id(`run-${animation}`)]!.animation!), v: (name: string) => rt.value(rt.id(name), null) };
}

describe("a move of a list", () => {
  it("moves a list of numbers item by item", () => {
    const { p, v } = setup("grow");
    p.seek(0.5);
    expect(v("xs")).toEqual([1, 2]);
    p.seek(1);
    expect(v("xs")).toEqual([2, 3]);
  });

  it("moves a list of points item by item", () => {
    const { p, v } = setup("slide");
    p.seek(0.5);
    expect(v("ps")).toEqual([
      [1, 1],
      [3, 3],
    ]);
  });

  it("mixes a list of colors item by item", () => {
    const { p, v } = setup("fade");
    p.seek(0.5);
    expect(v("cs")).toEqual(["#800080ff", "#800080ff"]);
    p.seek(1);
    expect(v("cs")).toEqual(["#0000ffff", "#ff0000ff"]);
  });

  it("writes a list of another length from its start", () => {
    const longer = setup("longer");
    longer.p.seek(0);
    expect(longer.v("ys")).toEqual([5, 6, 7]);
    longer.p.seek(0.5);
    expect(longer.v("ys")).toEqual([5, 6, 7]);
    const shorter = setup("shorter");
    shorter.p.seek(0.5);
    expect(shorter.v("zs")).toEqual([5]);
  });

  // docs/spec/well-formedness.md, rule written-values, and docs/spec/reactivity.md, rule
  // writes-to-conditions.
  it("writes no list whose length breaks the (length n) of its target", () => {
    const { p, v } = setup("wrong");
    p.seek(0);
    expect(v("ws")).toEqual([1, 2]);
    p.seek(1);
    expect(v("ws")).toEqual([1, 2]);
    const rt = load("list-moves");
    rt.write(rt.id("ws"), null, [4, 5, 6]);
    expect(rt.value(rt.id("ws"), null)).toEqual([1, 2]);
    rt.write(rt.id("ws"), null, [4, 5]);
    expect(rt.value(rt.id("ws"), null)).toEqual([4, 5]);
  });

  it("works out the same value with valueAt", () => {
    const grow = setup("grow");
    expect(grow.p.valueAt(0.5)).toEqual([1, 2]);
    const longer = setup("longer");
    expect(longer.p.valueAt(0.25)).toEqual([5, 6, 7]);
  });
});

describe("lerp of two lists", () => {
  it("gives the values that the compiler folds", () => {
    const rt = load("list-moves");
    const v = (name: string) => rt.value(rt.id(name), null);
    expect(v("ln")).toEqual(v("fl"));
    expect(v("lp")).toEqual(v("fp"));
    expect(v("lc")).toEqual(v("fc"));
    expect(v("ld")).toEqual(v("fd"));
    expect(v("lp")).toEqual([
      [1, 1],
      [3, 3],
    ]);
    expect(v("lc")).toEqual(["#800080ff"]);
    expect(v("ld")).toBeNull();
  });

  it("uses the transparent color for each color that is none (Rule number-functions)", () => {
    const rt = load("list-moves");
    const v = (name: string) => rt.value(rt.id(name), null);
    expect(v("lnn")).toEqual(["#00000000", "#ff0000ff"]);
    expect(v("lnn")).toEqual(v("fnn"));
    expect(v("nn")).toBe("#00000000");
  });
});
