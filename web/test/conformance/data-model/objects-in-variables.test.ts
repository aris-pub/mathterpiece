// Conformance tests of the rules variables and records (docs/spec/data-model.md), for variables that
// hold objects and for (rec …).
import { describe, expect, it } from "vitest";
import { compile, live } from "../compile.ts";
import { input, page, pass, valueOf } from "../controls/shared.ts";

const press = (): void => {
  input("mtp-button", "button").click();
  pass(0.2);
};

describe("rule variables: a variable that holds an object", () => {
  const SCENE = "(scene s (circle c) (circle d (r 2) (x 5))) ";

  it("reads the attributes of the object that it holds, and follows a write", () => {
    const model = page(
      '<mtp-button model="m" name="b"></mtp-button>',
      compile(`${SCENE}(var sel circle c) (real v sel.r) (point at sel.pos) (button b (jump sel d))`),
    );
    expect([valueOf(model, "v"), valueOf(model, "at")]).toEqual([1, [0, 0]]);
    press();
    expect([valueOf(model, "v"), valueOf(model, "at")]).toEqual([2, [5, 0]]);
  });

  it("may hold none until a writer writes an object", () => {
    const model = page(
      '<mtp-button model="m" name="b"></mtp-button>',
      compile(`${SCENE}(var sel circle|none none) (real|none v sel.r) (button b (jump sel d))`),
    );
    expect(valueOf(model, "v")).toBeNull();
    press();
    expect(valueOf(model, "v")).toBe(2);
  });

  it("is the same object as its declaration", () => {
    const [, v] = live(`${SCENE}(var sel circle c) (bool same (= sel c)) (bool other (= sel d))`);
    expect([v("same"), v("other")]).toEqual([true, false]);
  });
});

describe("rule records: (rec …) creates a record whose attributes are bound or const", () => {
  it("computes a bound attribute again, and a const one once", () => {
    const [rt, v] = live(
      "(real k 1) (interface two (real a) (real b)) (var s two (rec (real a k) (real b const@2))) (real va s.a) (real vb s.b)",
    );
    expect([v("va"), v("vb")]).toEqual([1, 2]);
    rt.write(rt.id("k"), null, 7);
    expect([v("va"), v("vb")]).toEqual([7, 2]);
  });

  it("reads an attribute in the attributes after it", () => {
    const [rt, v] = live("(real k 1) (real v (let ((q (rec (real a (* 2 k)) (real b (+ a 1))))) q.b))");
    expect(v("v")).toBe(3);
    rt.write(rt.id("k"), null, 5);
    expect(v("v")).toBe(11);
  });

  it("is passed to a function and returned by one", () => {
    const [, v] = live(
      "(real k 3) (interface wide (real width)) (func twice ((wide o)) (rec (real width (* 2 o.width))))" +
        " (real v (let ((q (twice (rec (real width k))))) q.width))",
    );
    expect(v("v")).toBe(6);
  });
});

describe("rule interfaces: a value is read through the attributes that the interface lists", () => {
  it("holds points and shapes", () => {
    const [, v] = live(
      "(func across ((positioned o)) (+ o.x o.y)) (point p [1 2]) (scene s (circle c (x 3) (y 4)))" +
        " (real a (across p)) (real b (across c))",
    );
    expect([v("a"), v("b")]).toEqual([3, 7]);
  });
});

describe("rule function-types: a parameter of a motif that is a function", () => {
  it.each([
    ["(m a)", 3],
    ["(m a (g (fn x (* 4 x))))", 8],
    ["(m a (g twice))", 4],
    ["(m a (g (fn x (* k x))))", 10],
  ])("%s", (shape, r) => {
    const [, v] = live(
      `(real k 5) (func twice ((real x)) (* 2 x)) (motif m ((func[real real] g (fn ((real x)) (+ x 1))) (real n 2)) (circle c (r (max 0 (g n))))) (scene s ${shape}) (real out a.c.r)`,
    );
    expect(v("out")).toBe(r);
  });
});
