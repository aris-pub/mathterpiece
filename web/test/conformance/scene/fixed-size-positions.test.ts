// Conformance tests of the rule fixed-size-positions (docs/spec/scene.md).
import { describe, expect, it } from "vitest";
import { live } from "../compile.ts";

const GRIP = "(scene s (group grip (shift [1 2]) (fixed-size true) (circle c (x 10) (y 3) (r 6)) (circle d (x c.x))))";

describe("rule fixed-size-positions", () => {
  it("the position of a member, read outside the group, is the shift of the group", () => {
    const [rt, v] = live(`${GRIP} (point p c.pos) (real x c.x) (real y c.y)`);
    expect([v("p"), v("x"), v("y")]).toEqual([[1, 2], 1, 2]);
    rt.write(rt.id("c"), "x", 20);
    expect(v("p")).toEqual([1, 2]);
    rt.write(rt.id("grip"), "shift", [4, 5]);
    expect([v("p"), v("x")]).toEqual([[4, 5], 4]);
  });

  it("the position of a member, read inside the group, is its own", () => {
    const [, v] = live(GRIP);
    expect(v("d", "x")).toBe(10);
  });

  it("the box of the group is the point at its shift", () => {
    const [, v] = live(`${GRIP} (point a (top-right grip)) (point b (bottom grip))`);
    expect([v("a"), v("b")]).toEqual([
      [1, 2],
      [1, 2],
    ]);
  });

  it("a row places the group as a point", () => {
    const [, v] = live(
      "(scene s (row w (gap 0.5) (circle a (r 1)) (group h (fixed-size true) (circle_ (r 6))) (circle b (r 1)))) (point l (left b)) (point r (right a))",
    );
    expect((v("l") as number[])[0]! - (v("r") as number[])[0]!).toBeCloseTo(1);
  });
});
