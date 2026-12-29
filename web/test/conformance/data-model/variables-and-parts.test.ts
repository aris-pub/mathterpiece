// Conformance tests of the rules variables, values and records (docs/spec/data-model.md), and of
// exists-when (docs/spec/scene.md) and term-exists (docs/spec/formulas.md), for what a write
// changes on the page.
import { describe, expect, it } from "vitest";
import { runtimeOf } from "../../../src/elements.ts";
import { input, open, pass } from "../accessibility/shared.ts";
import { live } from "../compile.ts";

const near = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e9) / 1e9 + 0 : Array.isArray(v) ? v.map(near) : v);

/** Presses the button b of a source, and gives a reader of the values of its variables. */
function pressed(source: string) {
  const o = open(source, "mtp-button b");
  const rt = runtimeOf(o.model)!;
  input("mtp-button", "button").click();
  pass(0.1);
  return (name: string, attr: string | null = null) => rt.value(rt.id(name), attr);
}

describe("rule variables: a free variable, however its first value is written", () => {
  it.each([
    ["(real k 1)", "k"],
    ["(real k (let ((q 1)) q))", "k"],
    ["(func f ((real x)) x) (real k (sum (map {1} f)))", "k"],
    ["(real k free@(max 1 0))", "k"],
    ["(foreach i 2 (real @'k-{i}' i))", "k-1"],
    ["(foreach i 2 (real @'k-{i}' (* i 1)))", "k-1"],
  ])("%s: what reads it follows a write", (declared, name) => {
    const v = pressed(`${declared} (real j (* 2 ${name})) (button b (jump ${name} 5))`);
    expect([v(name), v("j")]).toEqual([5, 10]);
  });

  it("a variable that reads a const variable is const", () => {
    const [rt, v] = live("(real c const@2) (real k (* 2 c)) (real j (+ k 1))");
    rt.write(rt.id("k"), null, 9);
    expect([v("k"), v("j")]).toEqual([4, 5]);
  });
});

describe("rule values: a write to a part of a primitive", () => {
  it.each<[string, string, string, unknown]>([
    ["(complex c 3+4i)", "(jump c.re 5)", "(real w c.im)", 4],
    ["(complex c 3+4i)", "(jump c.re 5)", "(real w c.re)", 5],
    ["(complex c 3+4i)", "(jump c.im 1)", "(real w c.im)", 1],
    ["(complex c 3+4i)", "(jump c.mod 10)", "(real w c.re)", 6],
    ["(complex c 0+5i)", "(jump c.arg 0)", "(real w c.re)", 5],
    ["(point c [3 4])", "(jump c.x 9)", "(real w c.y)", 4],
    ["(point c [3 4])", "(jump c[1] 9)", "(real w c.y)", 9],
    ["(point c [3 4])", "(jump c.mod 10)", "(real w c.y)", 8],
    ["(point c [0 5])", "(jump c.arg 0)", "(real w c.x)", 5],
    ["(color c #'000000')", "(jump c.r 0.5)", "(real w c.r)", 0.5],
    ["(color c #'0000ff')", "(jump c.r 0.5)", "(real w c.b)", 1],
    ["(color c #'0000ff')", "(jump c.a 0.25)", "(real w c.a)", 0.25],
    ["(list[real] c {1 2 3})", "(jump c[1] 9)", "(real w (sum c))", 13],
    ["(list[point] c {[1 2] [3 4]})", "(jump c[1].x 9)", "(real w (. (or? (. c 1) [0 0]) 'x'))", 9],
    ["(list[list[real]] c {{1 2} {3 4}})", "(jump c[0][1] 9)", "(real w (sum (or? (. c 0) {0})))", 10],
    ["(scene s (circle q (fill #'0000ff')))", "(jump q.fill.g 1)", "(real w (or? q.fill.g 0))", 1],
    ["(scene s (circle q (pos [3 4])))", "(jump q.pos.mod 10)", "(real w q.x)", 6],
  ])("%s %s: %s", (declared, effect, read, expected) => {
    const v = pressed(`${declared} ${read} (button b ${effect})`);
    expect(near(v("w"))).toBe(expected);
  });

  it("a channel changes in the light value and in the dark value", () => {
    const v = pressed("(color c (light-dark #'0000ff' #'00ff00')) (button b (jump c.r 1))");
    expect(v("c")).toBe("light-dark(#ff00ffff, #ffff00ff)");
  });

  it("the value that another variable took before the write does not change", () => {
    const v = pressed("(list[real] c {1 2}) (list[real] d free@c) (button b (jump c[0] 9))");
    expect([v("c"), v("d")]).toEqual([
      [9, 2],
      [1, 2],
    ]);
  });
});

describe("rule records: a variable that holds a record", () => {
  it.each(["const@#'000080'", "free@#'000080'"])("reads the attributes of the record that it holds (%s)", (ink) => {
    const v = pressed(
      `(interface inky (color ink)) (record day (color ink ${ink})) (record night (color ink const@#'ffffff')) (var look inky day) (color c look.ink) (button b (jump look night))`,
    );
    expect(v("c")).toBe("#ffffffff");
  });

  it("before any write", () => {
    const [, v] = live("(interface inky (color ink)) (record day (color ink const@#'000080')) (var look inky day) (color c look.ink)");
    expect(v("c")).toBe("#000080ff");
  });
});

describe("rules exists-when and term-exists: a condition that reads what comes after the shape", () => {
  it.each([
    ["a variable of the scene", "(scene s (circle|none c) (bool on true) (exists-when c on))", "on"],
    ["a shape after it", "(scene s (circle|none c) (circle d (r 5)) (exists-when c (> d.r 1)))", "d.r"],
    ["a variable of the body of a motif", "(motif m ((bool show true)) (circle|none c) (bool on (and show true)) (exists-when c on)) (scene s (m z) (m q))", "q.show"],
  ])("%s", (_, scene, target) => {
    const o = open(`${scene} (button b (jump ${target} ${target === "d.r" ? "0" : "false"}))`, "mtp-button b");
    const rt = runtimeOf(o.model)!;
    const i = rt.id(target === "q.show" ? "q.c" : "c");
    expect(rt.exists(i)).toBe(true);
    input("mtp-button", "button").click();
    pass(0.1);
    expect(rt.exists(i)).toBe(false);
    if (target === "q.show") expect(rt.exists(rt.id("z.c"))).toBe(true);
  });

  it("a term, and a variable in the body of its formula", () => {
    const o = open("(formula f $'\\term{a}{x}' (bool show true) (term a (opacity (if show 1 0.5))) (exists-when a show)) (button b (jump f.show false))", "mtp-button b");
    const rt = runtimeOf(o.model)!;
    expect([rt.exists(rt.id("f.a")), rt.value(rt.id("f.a"), "opacity")]).toEqual([true, 1]);
    input("mtp-button", "button").click();
    pass(0.1);
    expect(rt.exists(rt.id("f.a"))).toBe(false);
  });

  it("a shape whose attribute is always none never exists", () => {
    const [rt, v] = live("(scene s (circle|none c (r none)) (circle d)) (bool there (some? c)) (real n (or? c.x 7))");
    expect([rt.exists(rt.id("c")), v("there"), v("n")]).toEqual([false, false, 7]);
  });
});
