// Conformance tests of the rule const-value (docs/spec/binding-time.md): the value of X is computed
// once, when the page opens, and the container then rejects every attempted write.
import { FileRuntime } from "../../file-runtime.ts";
import { describe, expect, it } from "vitest";
import { corruptProblem } from "../../../src/corrupt.ts";
import { Runtime } from "../../../src/runtime.ts";
import { compile, live } from "../compile.ts";

describe("rule const-value: a const container whose X is not known when compiling", () => {
  it("keeps the value that X has when the page opens", () => {
    const [rt, v] = live(`(real k 2) (real c const@(* 3 k)) (real d const@(+ c 1)) (real b (* 2 d))`);
    expect([v("c"), v("d"), v("b")]).toEqual([6, 7, 14]);
    rt.write(rt.id("k"), null, 5);
    expect([v("c"), v("d"), v("b")]).toEqual([6, 7, 14]);
  });

  it.each([9, null])("rejects a write of %s", (x) => {
    const [rt, v] = live(`(real k 2) (real|none c const@k) (real|none e const@3)`);
    rt.write(rt.id("c"), null, x);
    rt.write(rt.id("e"), null, x);
    expect([v("c"), v("e")]).toEqual([2, 3]);
  });

  it("reads the attributes and the position of a shape once", () => {
    const [rt, v] = live(
      `(scene s (circle c (pos [1 2]) (r 3)) (circle d (pos (const c.pos)) (r const@c.r))) (point p const@c.pos)`,
    );
    const c = rt.id("c");
    for (const attr of ["x", "y", "r"]) rt.write(c, attr, 8);
    for (const attr of ["x", "y", "r"]) rt.write(rt.id("d"), attr, 9);
    expect([v("d", "x"), v("d", "y"), v("d", "r"), v("p")]).toEqual([1, 2, 3, [1, 2]]);
  });

  it("places a shape by a const attribute of its frame", () => {
    const [rt, v] = live(`(real k 2) (scene s (circle c (r 1) (shift-x const@k))) (real x c.x)`);
    expect(v("x")).toBe(2);
    rt.write(rt.id("k"), null, 5);
    expect(v("x")).toBe(2);
  });

  it("sets the frame of a canvas once", () => {
    const [rt, v] = live(`(real k 2) (scene s (circle c (r 1))) (canvas w (shift-x const@k) (rotate const@(* 45 k)) s)`);
    const first = v("w", "transform") as number[];
    expect(first[4]).toBeCloseTo(2);
    rt.write(rt.id("k"), null, 5);
    expect(v("w", "transform")).toEqual(first);
  });

  it("reads a random value once", () => {
    const [rt, v] = live(`(import rand rand shuffled) (rand-seed sd 1)
(real c const@(rand 0 1)) (list[int] o const@(shuffled (range 0 8))) (real r (rand 0 1))`);
    const first = [v("c"), v("o"), v("r")];
    rt.write(rt.id("sd"), null, 2);
    expect([v("c"), v("o")]).toEqual(first.slice(0, 2));
    expect(v("r")).not.toBe(first[2]);
  });

  it("holds the attribute of a record, and of a shape declared with a motif", () => {
    const [rt, v] = live(`(real k 2 (>= 0)) (record p (real a const@k))
(motif m (((real (>= 0)) q 1)) (real w const@(* 2 q)) (circle c (r q))) (scene s (m d (q const@k)) (m e (q k)))
(real sum (+ p.a (+ d.q d.c.r) e.w))`);
    expect(v("sum")).toBe(10);
    rt.write(rt.id("k"), null, 5);
    expect([v("sum"), v("d", "q"), v("e", "q"), v("e", "w")]).toEqual([10, 2, 5, 4]);
  });

  it("brings its number into the interval of a modular type", () => {
    const [, v] = live(`(real a 400) (angle c const@a)`);
    expect(v("c")).toBe(40);
  });

  it("is none when its value breaks the conditions of a type that includes none", () => {
    const [, v] = live(`(real a 4) (type u (real (<= 1))) (u|none c const@a)`);
    expect(v("c")).toBe(null);
  });

  it("keeps a const part of the frame of a canvas whose other part is bound", () => {
    const source = `(real k 2) (real t 0) (scene s) (canvas v (shift-x const@k) (rotate t) s)`;
    expect(corruptProblem(compile(source))).toBe(null);
    const [rt, v] = live(source);
    expect(v("v", "transform")).toEqual([1, 0, 0, 1, 2, 0]);
    rt.write(rt.id("k"), null, 5);
    expect(v("v", "transform")).toEqual([1, 0, 0, 1, 2, 0]);
    rt.write(rt.id("t"), null, 90);
    const [a, b, c, d, e, f] = v("v", "transform") as number[];
    expect([a, b, c, d].map((x) => Math.round(x!))).toEqual([0, 1, -1, 0]);
    expect([e, f]).toEqual([2, 0]);
  });
});

describe("rule mtpc-folded: a const container of a .mtpc", () => {
  const SOURCE = "(real k 2) (real c const@k) (real w 1) (slider s w (from 0) (to 1))";
  const value = (d: ReturnType<typeof compile>, name: string) => d.objects[d.names[name]!]!.value as unknown as Record<string, unknown>;

  it("may hold a starting value", () => {
    expect(corruptProblem(compile(SOURCE))).toBe(null);
  });

  it("is corrupt when its starting value is known when compiling", () => {
    const d = compile(SOURCE);
    value(d, "c").start = ["lit", "real", 2];
    value(d, "c").deps = [];
    expect(corruptProblem(d)).toContain("known when compiling");
  });

  it("is corrupt when a writer writes to it", () => {
    const d = compile(SOURCE);
    (d.objects[d.names.s!] as unknown as { target: unknown }).target = [d.names.c, null];
    expect(corruptProblem(d)).toContain("is const");
  });

  it("is not computed again", () => {
    const rt = new FileRuntime(compile(SOURCE));
    const before = rt.evaluations;
    rt.write(rt.id("k"), null, 3);
    rt.value(rt.id("c"));
    expect(rt.evaluations).toBe(before);
  });
});
