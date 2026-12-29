// Conformance tests of the rules number-limit, matching, random-hash and rounding, for values that are
// known only while drawing (docs/spec/evaluation.md).
import { describe, expect, it } from "vitest";
import { same } from "../../../src/same.ts";
import { live } from "../compile.ts";

describe("rule number-limit: while drawing", () => {
  it("clamps a read of the mod of a point and of a complex", () => {
    const [, v] = live("(real big 1e150) (point p [big big]) (real m p.mod) (complex z (+ big (* big 1i))) (real n z.mod)");
    expect([v("m"), v("n")]).toEqual([1e150, 1e150]);
  });

  it("clamps a read of a position through frames", () => {
    const [, v] = live("(real big 1e150) (scene s (group g (scale-x 10) (circle c (x big)))) (real x c.x) (point p c.pos)");
    expect([v("x"), v("p")]).toEqual([1e150, [1e150, 0]]);
  });
});

describe("rule matching", () => {
  it("equal complex numbers match", () => {
    const [, v] = live("(real a 1) (complex y (+ a 1i)) (complex z (+ a 1i))");
    expect(same(v("y"), v("z"))).toBe(true);
  });

  it("reals match within a millionth of the larger, and within 1e-12", () => {
    expect([same(1e6, 1e6 + 0.5), same(1e6, 1e6 + 2), same(0, 1e-13), same(0, 1e-9)]).toEqual([true, false, true, false]);
    expect([same([1, 2], [1, 2 + 1e-9]), same([1, 2], [1]), same("a", "b"), same(true, true)]).toEqual([true, false, false, true]);
  });
});

describe("rule random-hash", () => {
  it("uses every digit of a seed beyond 2^53", () => {
    const [, v] = live("(import rand rand) (rand-seed s 1000000000000000000000000000000) (real a (rand)) (real b (rand)) (real c (rand)) (real d (rand))");
    expect(v("d")).toBe(0.9005455856677145);
  });
});

describe("rule rounding", () => {
  it("places rounds a value known only while drawing by its shortest decimal", () => {
    const [rt, v] = live("(real x 2.675) (real r (places x 2)) (real s (places (- x) 2)) (real t (places x 0))");
    expect([v("r"), v("s"), v("t")]).toEqual([2.68, -2.68, 3]);
    rt.write(rt.id("x"), null, 1.005);
    expect(v("r")).toBe(1.01);
  });
});
