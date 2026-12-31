// Conformance tests of the values of calls while drawing (docs/spec/evaluation.md): the runtime keeps
// the value of a call of a function that calls itself for the next call with the same arguments, and
// the value is the one that it has without this.
import { describe, expect, it } from "vitest";
import { live } from "../compile.ts";

const big = (x: unknown) => BigInt(x as number | bigint);
// The value of a function that adds 1 to the sum of two calls of itself, at the depth m, with the value
// of its last calls.
const doubled = (m: number, last: number) => 2n ** BigInt(m) * BigInt(last + 1) - 1n;

/** A function that calls itself twice in each step, with the same arguments. */
const down = (params: string, last: string, next: string) =>
  `(func[int] down ((int m) ${params}) (if (<= m 0) ${last} (+ 1 (down (- m 1) ${next}) (down (- m 1) ${next}))))`;

describe("rule same-value-at-both-times: a function that calls itself twice in each step", () => {
  it("a function that reads a variable, before and after a write", () => {
    const [rt, v] = live(`(int zz 0) ${down("", "zz", "")} (int v (down 100)) (int w (+ (down 90) (down 100)))`);
    expect(big(v("v"))).toBe(doubled(100, 0));
    rt.write(rt.id("zz"), null, 4);
    expect(big(v("v"))).toBe(doubled(100, 4));
    expect(big(v("w"))).toBe(doubled(90, 4) + doubled(100, 4));
  });

  // The arguments that change in each step are made again in each of the two calls.
  it.each([
    ["a real", "(real x)", "(+ x 0.5)", "1.5"],
    ["a complex", "(complex x)", "(* x 1i)", "1+2i"],
    ["a point", "(point x)", "(+ x [1 1])", "[0 0]"],
    ["a list", "(list[int] x)", "(joined x {1})", "{1}"],
    ["a list of lists", "(list[list[int]] x)", "(joined x {{1 2}})", "{{1}}"],
    ["a string", "(string x)", "f'{x}a'", "'a'"],
    ["a color", "(color x)", "(tint x 0.1)", "#'red'"],
    ["none", "(int|none x)", "none", "3"],
    ["a string or a list", "(string|list[int] x)", "(if (is x string) {1 2} 'a')", "'a'"],
    ["a shape", "(circle x)", "x", "s.c"],
    ["a function", "(func[int int] x)", "x", "(fn (i) (+ i 1))"],
  ])("with %s as an argument", (_, param, next, first) => {
    const [rt, v] = live(`(int zz 0) (scene s (circle c)) ${down(param, "zz", next)} (int v (down 100 ${first}))`);
    expect(big(v("v"))).toBe(doubled(100, 0));
    rt.write(rt.id("zz"), null, 2);
    expect(big(v("v"))).toBe(doubled(100, 2));
  });

  it("a function that reads no variable, with a long list as an argument", () => {
    const [rt, v] = live(`(list[int] ys {1 2 3 4 5 6 7 8 9 10}) ${down("(list[int] xs)", "(sum xs)", "(reversed xs)")} (int v (down 100 ys))`);
    expect(big(v("v"))).toBe(doubled(100, 55));
    rt.write(rt.id("ys"), null, [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]);
    expect(big(v("v"))).toBe(doubled(100, 10));
  });

  it("calls through a function that is passed", () => {
    const [rt, v] = live(`(int zz 1)
(func[int] twice ((func[int int] f) (int x)) (+ (f x) (f x)))
(func[int] a ((int m)) (if (<= m 0) zz (twice a (- m 1))))
(func[int] b ((int m)) (if (<= m 0) zz (sum (map {1 2} (fn (i) (b (- m 1)))))))
(int va (a 80)) (int vb (b 80))`);
    expect([big(v("va")), big(v("vb"))]).toEqual([2n ** 80n, 2n ** 80n]);
    rt.write(rt.id("zz"), null, 3);
    expect([big(v("va")), big(v("vb"))]).toEqual([3n * 2n ** 80n, 3n * 2n ** 80n]);
  });
});

describe("rule same-value-at-both-times: calls whose arguments differ", () => {
  // In the last step x and y are apart: two arguments taken for one would give two times one value.
  it.each([
    ["ints beyond 2^53", "int", "9007199254740992", "9007199254740993", "(if (= x 9007199254740992) one 3)"],
    ["reals", "real", "0.1", "0.10000000000000002", "(if (= x 0.1) one 3)"],
    ["ratios", "ratio", "1/3", "3333333333333333/10000000000000000", "(if (= x 1/3) one 3)"],
    ["complex numbers", "complex", "1+2i", "2+1i", "(if (= x 1+2i) one 3)"],
    ["points", "point", "[1 2]", "[2 1]", "(if (= x [1 2]) one 3)"],
    ["lists", "list[int]", "{1 23}", "{12 3}", "(if (= x {1 23}) one 3)"],
    ["lists of strings", "list[string]", "{'a' 'b'}", "{'a,b'}", "(if (= x {'a' 'b'}) one 3)"],
    ["lists of 12 items", "list[int]", "(range 0 12)", "(range 1 13)", "(if (= x[0] 0) one 3)"],
    ["strings", "string", "'1'", "'1,'", "(if (= x '1') one 3)"],
    ["none and 0", "int|none", "none", "0", "(if (none? x) one 3)"],
    ["a string and a list", "string|list[string]", "'a'", "{'a'}", "(if (is x string) one 3)"],
    ["shapes", "circle", "s.c", "s.d", "(if (= x s.c) one 3)"],
    ["records", "sized", "(rec (int w const@1))", "(rec (int w const@3))", "(if (= x.w 1) one 3)"],
    ["functions", "func[int int]", "(fn (i) one)", "(fn (i) (+ i 3))", "(x 0)"],
  ])("%s", (_, type, a, b, last) => {
    const [rt, v] = live(`(int one 1) (interface sized (int w)) (scene s (circle c) (circle d))
(func[int] f ((int m) (${type} x) (${type} y)) (if (<= m 0) ${last} (+ (f (- m 1) x y) (f (- m 1) y x))))
(int v (f 60 ${a} ${b}))`);
    expect(big(v("v"))).toBe(4n * 2n ** 59n);
    rt.write(rt.id("one"), null, 5);
    expect(big(v("v"))).toBe(8n * 2n ** 59n);
  });

  it("functions made by one fn, each with another value that it captured", () => {
    const [rt, v] = live(`(int one 1)
(func[int] f ((int m) (func[int int] x)) (cond ((> m 60) (+ (f 60 (fn ((int i)) (+ i m))) (f (- m 1) x)))
  ((<= m 0) (x one)) (else (+ (f (- m 1) x) (f (- m 1) x)))))
(int v (f 63 (fn ((int i)) i)))`);
    expect(big(v("v"))).toBe(2n ** 60n * (64n + 63n + 62n + 1n));
    rt.write(rt.id("one"), null, 2);
    expect(big(v("v"))).toBe(2n ** 60n * (65n + 64n + 63n + 2n));
  });
});

describe("rule dependencies: what a kept call read", () => {
  it("each container that a call read counts, also after a branch changes", () => {
    const [rt, v] = live(`(int a 1) (int b 10) (bool on true)
${down("", "(if on a b)", "")}
(int v (down 60))`);
    expect(big(v("v"))).toBe(doubled(60, 1));
    rt.write(rt.id("b"), null, 20);
    expect(big(v("v"))).toBe(doubled(60, 1));
    rt.write(rt.id("on"), null, false);
    expect(big(v("v"))).toBe(doubled(60, 20));
    rt.write(rt.id("b"), null, 30);
    expect(big(v("v"))).toBe(doubled(60, 30));
  });

  it("a container that is read only by a call that is kept inside another kept call", () => {
    // f reads only a before its last step, and only the calls of g read b.
    const [rt, v] = live(`(int a 1) (int b 1)
(func[int] g ((int m)) (if (<= m 0) b (+ (g (- m 1)) (g (- m 1)))))
(func[int] f ((int m)) (if (<= m 0) (+ a (g 40)) (+ (f (- m 1)) (f (- m 1)))))
(int v (f 40))`);
    expect(big(v("v"))).toBe(2n ** 40n * (1n + 2n ** 40n));
    rt.write(rt.id("b"), null, 2);
    expect(big(v("v"))).toBe(2n ** 40n * (1n + 2n ** 41n));
    rt.write(rt.id("a"), null, 5);
    expect(big(v("v"))).toBe(2n ** 40n * (5n + 2n ** 41n));
  });

  it("two variables that make the same call", () => {
    const [rt, v] = live(`(int zz 0) ${down("", "zz", "")} (int v (down 60)) (int w (down 60)) (int both (+ v w (down 60)))`);
    expect(big(v("both"))).toBe(3n * doubled(60, 0));
    rt.write(rt.id("zz"), null, 1);
    expect([big(v("w")), big(v("both"))]).toEqual([doubled(60, 1), 3n * doubled(60, 1)]);
  });
});

describe("rule point-reads: a kept call and the frames of the expression that calls the function", () => {
  it("a call from a group and the same call from the top level", () => {
    // The first step reads the r of a, which makes the call (f 40 e e) in the frame of g.
    const [rt, v] = live(`(point o [8 0])
(func[real] f ((int m) (circle c) (circle e)) (cond ((> m 40) (+ c.r (f 40 e e))) ((<= m 0) o.x)
  (else (+ (f (- m 1) c e) (f (- m 1) c e)))))
(scene s (circle e) (group g (shift [5 0]) (circle a (r (max 0 (f 40 e e))))))
(real v (f 41 a e))`);
    expect(v("v")).toBe(2 ** 40 * (3 + 8));
    rt.write(rt.id("g"), "shift-x", 1);
    expect(v("v")).toBe(2 ** 40 * (7 + 8));
  });

  it("a call that is made while a row is measured", () => {
    // The width of b reads o in the frame of b, whose place in the row depends on the box of b. The
    // value for a depth of 3, where nothing is kept, is the one for every depth.
    const width = (depth: number) => {
      const [, v] = live(`(point o [8 0])
(func[real] f ((int m)) (if (<= m 0) o.x (/ (+ (f (- m 1)) (f (- m 1))) 2)))
(scene s (row g (gap 1) (rect a (width 2) (height 1)) (rect b (width (max 0 (f ${depth}))) (height 1))))
(real v b.width) (point p (right b))`);
      return [v("v"), v("p")];
    };
    expect(width(40)).toEqual(width(3));
  });
});

describe("rule identity: a kept call and the objects that an evaluation makes", () => {
  it("each call makes a record of its own", () => {
    const [, v] = live(`(int zz 1) (interface sized (int w))
(func[sized] f ((int m)) (if (<= m 0) (rec (int w zz))
  (let ((a (f (- m 1))) (b (f (- m 1)))) (if (= a b) (rec (int w const@100)) b))))
(int v (. (f 10) 'w'))`);
    expect(v("v")).toBe(1);
  });
});
