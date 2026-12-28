// Conformance tests of the rule point-reads (docs/spec/evaluation.md).
import { describe, expect, it } from "vitest";
import { live } from "../compile.ts";

const rounded = (v: unknown): unknown => (Array.isArray(v) ? v.map(rounded) : Math.round((v as number) * 1e9) / 1e9 + 0);

describe("rule point-reads: a read of a point is converted into the coordinates of the reader", () => {
  const SCENE = "(scene s (circle o (x 1)) (group g (shift-x 5) (circle p (x 1)) (circle q (pos o.pos)) (circle r (x p.x))))";

  it("applies the frames of the container that are not frames of the expression", () => {
    const [, v] = live(`${SCENE} (real k p.x) (point c p.pos)`);
    expect([v("k"), v("c")]).toEqual([6, [6, 0]]);
  });

  it("undoes the frames of the expression that are not frames of the container", () => {
    const [, v] = live(SCENE);
    expect(v("q", "pos")).toEqual([-4, 0]);
  });

  it("converts nothing between two members of one group", () => {
    const [, v] = live(SCENE);
    expect(v("r", "x")).toBe(1);
  });

  it("undoes the frame of the shape whose argument the expression is", () => {
    const [, v] = live("(scene s (circle o (x 1)) (circle q (shift-x 3) (rotate 90) (pos o.pos))) (point drawn q.pos)");
    expect(rounded(v("drawn"))).toEqual([1, 0]);
  });

  it("converts through groups in groups, each frame from the nearest out", () => {
    const [, v] = live("(scene s (group a (rotate 90) (group b (shift-x 2) (circle c (x 1))))) (point p c.pos)");
    expect(rounded(v("p"))).toEqual([0, 3]);
  });

  it("converts each point of a list of points", () => {
    const [, v] = live("(scene s (group g (shift [0 2]) (polyline l (points {[0 0] [1 1]})))) (list[point] ps l.points)");
    expect(v("ps")).toEqual([
      [0, 2],
      [1, 3],
    ]);
  });

  it("converts a read of a shape declared with a motif through the frame of that shape", () => {
    const [, v] = live("(motif m () (circle c (x 1))) (scene s (m a (shift-x 4))) (real k a.c.x)");
    expect(v("k")).toBe(5);
  });

  it("gives a function the frames of the expression that calls it", () => {
    const [, v] = live(
      `(func at-x ((circle c)) c.x) (scene s (group g (shift-x 5) (circle p (x 1)) (circle r (x (at-x p))))) (real k (at-x p))`,
    );
    expect([v("k"), v("r", "x")]).toEqual([6, 1]);
  });

  it("converts no other read", () => {
    const [, v] = live("(scene s (group g (scale-x 2) (shift-x 5) (circle p (r 3) (x 1)))) (real k p.r)");
    expect(v("k")).toBe(3);
  });

  it("follows a frame that changes", () => {
    const [rt, v] = live("(real a 5) (scene s (circle o (x 1)) (group g (shift-x a) (circle q (pos o.pos)))) (real k q.x)");
    expect([v("q", "x"), v("k")]).toEqual([-4, 1]);
    rt.write(rt.id("a"), null, 2);
    expect([v("q", "x"), v("k")]).toEqual([-1, 1]);
  });
});
