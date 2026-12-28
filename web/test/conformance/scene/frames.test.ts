// Conformance tests of the rule frames (docs/spec/scene.md).
import { describe, expect, it } from "vitest";
import { apply } from "../../../src/builtins.ts";
import { live } from "../compile.ts";

const placed = (source: string, name: string, at: [number, number]) => {
  const [rt] = live(source);
  return (apply(rt.toScene(rt.id(name)), at) as number[]).map((n) => Math.round(n * 1e9) / 1e9 + 0);
};

describe("rule frames", () => {
  it("applies the scales first, then the rotation, then the shift", () => {
    const frame = "(scale-x 2) (scale-y 3) (rotate 90) (shift [10 0])";
    expect(placed(`(scene s (group g ${frame} (circle c (r 1))))`, "g", [1, 1])).toEqual([7, 2]);
  });

  it("applies the frame of a shape, then those of the groups around it", () => {
    const source = "(scene s (group a (scale-x 2) (group b (shift-x 1) (circle c (r 1) (rotate 90)))))";
    expect(placed(source, "c", [1, 0])).toEqual([2, 1]);
  });

  it("reads its own frame where the shape is drawn", () => {
    const [, v] = live("(scene s (circle c (r 1) (pos [1 0]) (scale-x 2) (rotate 90) (shift [0 5]))) (point p c.pos)");
    expect((v("p") as number[]).map((n) => Math.round(n * 1e9) / 1e9 + 0)).toEqual([0, 7]);
  });
});
