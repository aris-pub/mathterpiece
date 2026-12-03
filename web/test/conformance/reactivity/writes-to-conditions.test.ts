// Conformance tests of the rule writes-to-conditions (docs/spec/reactivity.md): a number below the c
// of (>= c), or above the c of (<= c), becomes c, and a container declared real holds it as a real
// (docs/spec/evaluation.md, rule number-types).
import { describe, expect, it } from "vitest";
import { Player } from "../../../src/player.ts";
import { live } from "../compile.ts";

/** The text of p, declared with the conditions, after a write of x. */
function after(conditions: string, x: number): unknown {
  const [rt, v] = live(`(real p 0.5 ${conditions}) (string shown (fmt p))`);
  rt.write(rt.id("p"), null, x);
  return v("shown");
}

describe("rule writes-to-conditions: a number written to a real", () => {
  it.each([
    ["(>= 0) (<= 1)", 1.4, "1.0"],
    ["(>= 0) (<= 1)", -3, "0.0"],
    ["(>= 0.0) (<= 1.0)", 1.4, "1.0"],
    ["(>= 1/4) (<= 2/3)", 1.4, "0.6666666666666666"],
    ["(>= 1/4) (<= 2/3)", 0, "0.25"],
    ["(>= 0) (<= 1)", 1, "1.0"],
    ["(>= 0) (<= 1)", 0.75, "0.75"],
  ])("is held as a real with the conditions %s after a write of %s", (conditions, x, text) => {
    expect(after(conditions, x)).toBe(text);
  });

  it.each([
    ["(jump p 3)", "3.0"],
    ["(jump p n)", "3.0"],
    ["(jump p 1/2)", "0.5"],
    ["(jump p q)", "0.5"],
    ["(move p (to 3) (duration 1))", "3.0"],
  ])("is held as a real when the writer is %s", (movement, text) => {
    const [rt, v] = live(`(real p 7) (int n 3) (ratio q 1/2) (string shown (fmt p)) (button b ${movement})`);
    const player = new Player(rt, rt.objects[rt.id("b")]!.animation!);
    player.seek(player.duration);
    expect(v("shown")).toBe(text);
  });

  it.each([
    ["(jump ps {1 2})", "{1.0 2.0}"],
    ["(jump ps {1/2 1/3})", "{0.5 0.3333333333333333}"],
    ["(jump ps {q q})", "{0.5 0.5}"],
  ])("is held as a real in a list when the writer is %s", (movement, text) => {
    const [rt, v] = live(`(list[real] ps {7.5 8}) (ratio q 1/2) (string shown (fmt ps)) (button b ${movement})`);
    new Player(rt, rt.objects[rt.id("b")]!.animation!).seek(0);
    expect(v("shown")).toBe(text);
  });
});
