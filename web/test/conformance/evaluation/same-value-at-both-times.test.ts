// Conformance tests of the rule same-value-at-both-times (docs/spec/evaluation.md).
import fc from "fast-check";
import { describe, expect, it } from "vitest";
import { same } from "../../../src/same.ts";
import { live } from "../compile.ts";
import { bothTimes, bothTimesMany, real } from "./shared.ts";

const X = fc.double({ min: -100, max: 100, noNaN: true });
const CONSTANT = fc.double({ min: -1000, max: 1000, noNaN: true }).map(real);
// A divisor that is never 0, since a division by a known 0 is a compile error.
const DIVISOR = fc.constantFrom("3.0", "0.1", "-7.5", "1e-3", "1e10");

// An expression of X. It leaves out the functions on reals, such as sin and exp, that may differ at
// the two times today (mtp-ydd4.7.38), and sums of more than two reals, which are tested below.
const { expr: EXPRESSION } = fc.letrec<{ expr: string }>((tie) => ({
  expr: fc.oneof(
    { maxDepth: 3, depthSize: "small" },
    fc.constant("X"),
    CONSTANT,
    fc.tuple(tie("expr"), tie("expr")).map(([a, b]) => `(+ ${a} ${b})`),
    fc
      .tuple(fc.constantFrom("-", "*"), fc.array(tie("expr"), { minLength: 2, maxLength: 3 }))
      .map(([op, args]) => `(${op} ${args.join(" ")})`),
    fc.tuple(tie("expr"), DIVISOR).map(([a, d]) => `(/ ${a} ${d})`),
    tie("expr").map((a) => `(sqrt (abs ${a}))`),
    tie("expr").map((a) => `(abs ${a})`),
    tie("expr").map((a) => `(round ${a})`),
  ),
}));

describe("rule same-value-at-both-times: folded and drawn values are the same", () => {
  const cases: [string, (x: string) => string, string, string?][] = [
    ["+", (x) => `(+ ${x} 0.1)`, "0.2"],
    ["*", (x) => `(* ${x} 3)`, "0.1"],
    ["/", (x) => `(/ 1 ${x})`, "3", "real|none"],
    ["sqrt", (x) => `(sqrt ${x})`, "2", "real|none"],
    ["sin", (x) => `(sin ${x})`, "0.5"],
    ["round", (x) => `(round ${x})`, "2.5", "int"],
    ["format", (x) => `f'{${x}:.2f}'`, "0.125", "string"],
  ];
  for (const [what, expr, x, type] of cases) {
    it(what, () => {
      const [folded, drawn] = bothTimes(expr, x, type);
      expect(drawn).toEqual(folded);
    });
  }

  it.each<[string, unknown]>([
    ["(= a b)", false],
    ["(!= a b)", true],
    ["(is a string)", true],
    ["(has? xs b)", false],
    ["(. (distinct {a b}) 'length')", 2],
  ])("a string with the text of a color: %s", (expr, value) => {
    const held = (hold: (v: string) => string) => {
      const text = `(string|color a ${hold("'#ff0000ff'")}) (string|color b ${hold("#'red'")}) (list[string|color] xs ${hold("{'#ff0000ff'}")})`;
      return live(`${text} (bool|int v ${expr})`)[1]("v");
    };
    expect([held((v) => `const@${v}`), held((v) => v)]).toEqual([value, value]);
  });

  // Each run compiles one source that holds every case of the run.
  it("a generated expression of +, -, *, /, sqrt, abs and round", () => {
    fc.assert(
      fc.property(fc.array(fc.tuple(EXPRESSION, X), { minLength: 1, maxLength: 12 }), (cases) =>
        bothTimesMany(cases).every(([folded, drawn]) => folded === drawn),
      ),
      { numRuns: 8 },
    );
  });

  it(
    "a sum of three reals, exact and rounded once at both times",
    () => {
      const sums = fc
        .tuple(fc.constantFrom("(+ X A B)", "(sum {X A B})"), X, CONSTANT, CONSTANT)
        .map(([form, x, a, b]): [string, number] => [form.replace("A", a).replace("B", b), x]);
      fc.assert(
        fc.property(fc.array(sums, { minLength: 1, maxLength: 12 }), (cases) =>
          bothTimesMany(cases).every(([folded, drawn]) => folded === drawn),
        ),
        { numRuns: 8, examples: [[[["(+ X 0.1 0.2)", 0.3]]]], endOnFailure: true },
      );
    },
  );

  it("a generated number with a format spec", () => {
    const cases = fc.array(
      fc.tuple(
        fc.integer({ min: 0, max: 6 }).map((places) => `f'{X:.${places}f}'`),
        fc.double({ min: -1e6, max: 1e6, noNaN: true }),
      ),
      { minLength: 1, maxLength: 12 },
    );
    fc.assert(
      fc.property(cases, (cases) => bothTimesMany(cases, "string").every(([folded, drawn]) => folded === drawn)),
      { numRuns: 8 },
    );
  });

  it("a ratio", () => {
    const [rt, v] = live(`(int n 2 (>= 0) (<= 10)) (bool a (= (+ (/ n 10) 1/5) 3/10))`);
    rt.write(rt.id("n"), null, 1);
    expect(v("a")).toBe(true);
  });

  it("an int beyond 2^53", () => {
    const [rt, v] = live(`(int n 1 (>= 0) (<= 100)) (int a (+ (^ 2 n) 1))`);
    rt.write(rt.id("n"), null, 60);
    expect(BigInt(v("a") as number)).toBe(2n ** 60n + 1n);
  });

  // A value of type real is a real (docs/spec/evaluation.md, rule number-types). V is the real 2 from
  // the int 2, known when compiling in the folded value and only while drawing in the drawn one.
  it.each([
    "(let ((a V)) (fmt (map {1 2.5} (fn ((real b)) (* a b)))))",
    "(let ((a V)) (concat 'x' (or? (first (map {1} (fn ((real b)) (fmt a))) (fn s true)) 'none')))",
    "(app (fn ((real x)) (+ x V)) 3)",
    "(fmt (cadd V))",
    "(fmt (cadd (+ V 0.5)))",
    "(fmt (abs V))",
    "(fmt (^ V 3))",
    "(fmt (^ V -1))",
    "(fmt (mod V 2))",
    "(fmt (- V))",
    "(fmt (sum {V 3 4}))",
    "(fmt (sum {V 3 4.5}))",
    "(fmt (max {V 1.0}))",
    "(fmt (sorted {V 1 3.0} (fn ((real x)) x)))",
    "(fmt (reversed {V 1 3.0}))",
    "(fmt (joined {V 1} {3.0}))",
    "(fmt (slice {V 1 3.0} 0 2))",
    "(fmt (repeated V 2))",
    "(fmt (reduce {V 3} 1 (fn ((real a) (real b)) (* a b))))",
    "(fmt (+ {V 2.5} {1 1}))",
    "(fmt (* 2 {V 2.5}))",
    "(fmt (lerp V 4 1))",
    "(fmt (sqrt (* V V)))",
    "(fmt {{V 1.5} {1}})",
    "f'{V:>5}'",
    "f'{V:.1f}'",
    "(fmt {[V 1] [2 3]})",
    "(fmt (where {V 1 3.5} (fn ((real x)) (> x 1))))",
    "(fmt (. {V 1 3.5} 0))",
    "(fmt (cond ((> V 5) 1.5) (else V)))",
    "(fmt (abs (- V)))",
    "(fmt (fact V))",
    "(fmt (cmul V))",
    "(fmt (csub V))",
    "(let ((a V) (f (fn ((real b)) (+ a b)))) (fmt {(f 1) (f 1.5)}))",
  ])("a real that was an int: %s", (e) => {
    const [, v] = live(`(real k 1)
(func[complex] cmul ((complex z)) (* z 1+2i))
(func[complex] csub ((complex z)) (- z))
(func[real] twice ((real x)) (* 2 x))
(func[string] app ((func[real real] f) (real x)) (fmt (f x)))
(func[complex] cadd ((complex z)) (+ z 1))
(func[real] fact ((real x)) (if (> x 0) (* x (fact (- x 1))) 1))
(func[real] own ((real x)) x)
(string|none folded ${e.replaceAll("V", "(own 2)")})
(string|none drawn ${e.replaceAll("V", "(own (if (> k 0) 2 1.5))")})`);
    expect(v("drawn")).toBe(v("folded"));
  });

  // Each is an int or a ratio that goes where a real is declared.
  const KINDS: [string, string][] = [
    ["(shown N)", "2.0"],
    ["(shown Q)", "0.5"],
    ["(fmt (real-of N))", "2.0"],
    ["(fmt (real-of Q))", "0.5"],
    ["(fmt (maybe N))", "2.0"],
    ["(fmt {1.5 N})", "{1.5 2.0}"],
    ["(fmt {1.5 Q})", "{1.5 0.5}"],
    ["(listed {N 3})", "{2.0 3.0}"],
    ["(listed {Q 1/3})", "{0.5 0.3333333333333333}"],
    ["(nested {{N} {Q}})", "{{2.0} {0.5}}"],
    ["(fmt (reals {Q N}))", "{0.5 2.0}"],
    ["(fmt (joined {Q} {1.5}))", "{0.5 1.5}"],
    ["(fmt (map {N 3} (fn x (+ x 0.5))))", "{2.5 3.5}"],
    ["(fmt (map {N Q} real-of))", "{2.0 0.5}"],
    ["(fmt (or? (maybe N) 3))", "2.0"],
    ["(fmt (max {Q 1/3} 0.1))", "0.5"],
    ["(fmt (complex-of N))", "2.0+0.0i"],
    ["(fmt (let ((a N)) (real-of a)))", "2.0"],
    ["(fmt (/ (real-of 1) N))", "0.5"],
    ["(fmt (^ (real-of N) 3))", "8.0"],
    ["(fmt N)", "2"],
    ["(fmt Q)", "1/2"],
    ["(fmt {N Q})", "{2 1/2}"],
  ];
  it.each(KINDS)("an int or a ratio: %s", (e, text) => {
    const [, v] = live(`(int n 2)
(ratio q 1/2)
(func[string] shown ((real x)) (fmt x))
(func[real] real-of ((real x)) x)
(func[real|none] maybe ((real|none x)) x)
(func[string] listed ((list[real] xs)) (fmt xs))
(func[string] nested ((list[list[real]] xs)) (fmt xs))
(func[list[real]] reals ((list[real] xs)) xs)
(func[complex] complex-of ((complex z)) z)
(string|none folded ${e.replaceAll("N", "2").replaceAll("Q", "1/2")})
(string|none drawn ${e.replaceAll("N", "n").replaceAll("Q", "q")})`);
    expect([v("folded"), v("drawn")]).toEqual([text, text]);
  });

  it("an int in a variable, an attribute and a list of reals", () => {
    const [rt, v] = live(`(real x 2) (real y const@2) (real z) (real|none u 2) (list[real] xs {1 1/2}) (real w (>= 1))
(scene s (circle c (r 3)))
(int n 4)
(real b n)
(bool on true)
(string i1 (fmt (if on n 1.5))) (string i2 (fmt (if on {1/2 n} {1.5})))
(string a (fmt {x y z w})) (string|none au (fmt u)) (string axs (fmt xs)) (string ar (fmt c.r)) (string ab (fmt b)) (string ay (fmt y))`);
    expect([v("a"), v("au"), v("axs"), v("ar"), v("ab"), v("ay")]).toEqual(["{2.0 2.0 0.0 1.0}", "2.0", "{1.0 0.5}", "3.0", "4.0", "2.0"]);
    expect([v("i1"), v("i2")]).toEqual(["4.0", "{0.5 4.0}"]);
    rt.write(rt.id("x"), null, 5);
    expect(v("a")).toBe("{5.0 2.0 0.0 1.0}");
  });

  it("a ratio shown in a string", () => {
    const [rt, v] = live(`(int n 2 (>= 0) (<= 10)) (string folded f'{(/ 3 10)}') (string drawn f'{(/ n 10)}')`);
    rt.write(rt.id("n"), null, 3);
    expect(v("drawn")).toBe(v("folded"));
  });

  it("an int beyond 2^53 shown in a string", () => {
    const [rt, v] = live(`(int n 1 (>= 0) (<= 100))
(string folded f'{(+ (^ 2 60) 1)} {(+ (^ 2 60) 1):,} {(+ (^ 2 60) 1):x}')
(string drawn f'{(+ (^ 2 n) 1)} {(+ (^ 2 n) 1):,} {(+ (^ 2 n) 1):x}')`);
    rt.write(rt.id("n"), null, 60);
    expect(v("drawn")).toBe(v("folded"));
  });

  it("a ratio with a numerator beyond 2^53", () => {
    const [rt, v] = live(`(int n 1 (>= 0) (<= 100))
(ratio folded (/ (+ (^ 2 60) 1) 3))
(ratio drawn (/ (+ (^ 2 n) 1) 3))
(bool same (= drawn folded))
(bool exact (= (* drawn 3) (+ (^ 2 n) 1)))
(bool apart (!= (* drawn 3) (^ 2 n)))`);
    rt.write(rt.id("n"), null, 60);
    expect(v("same")).toBe(true);
    expect(v("exact")).toBe(true);
    expect(v("apart")).toBe(true);
  });

  it("a ratio read as a real", () => {
    const [rt, v] = live(`(int n 2 (>= 0) (<= 10)) (real folded (/ 1 3)) (real drawn (/ n 3)) (real sine (sin (/ n 3)))`);
    rt.write(rt.id("n"), null, 1);
    expect(v("drawn")).toBe(v("folded"));
    expect(v("sine")).toBe(Math.sin(1 / 3));
  });

  it("a sum of a list of ratios", () => {
    const [rt, v] = live(`(int n 2 (>= 0) (<= 10))
(list[ratio] xs {(/ n 10) 1/5})
(bool a (= (sum xs) 3/10))
(bool b (= (min xs) 1/10))`);
    rt.write(rt.id("n"), null, 1);
    expect(v("a")).toBe(true);
    expect(v("b")).toBe(true);
  });

  it("an int and a ratio given to a function and given back", () => {
    const [rt, v] = live(`(int n 2 (>= 0) (<= 100))
(func half ((int k)) (/ k 2))
(func plus ((ratio r)) (+ r 1/3))
(bool a (= (plus (half n)) 5/6))
(int big (+ (^ 2 n) 1))`);
    rt.write(rt.id("n"), null, 1);
    expect(v("a")).toBe(true);
    rt.write(rt.id("n"), null, 60);
    expect(BigInt(v("big") as bigint)).toBe(2n ** 60n + 1n);
  });

  // Math.exp and Math.log differ from the correctly rounded result for these values.
  const transcendental: [string, (x: string) => string, number][] = [
    ["exp", (x) => `(exp ${x})`, -0.18259651632236285],
    ["log", (x) => `(log ${x})`, 10.550984760064562],
    ["log to a base", (x) => `(log ${x} 3.7)`, 9.797238971423132],
  ];
  for (const [what, expr, x] of transcendental) {
    it(what, () => {
      const [folded, drawn] = bothTimes(expr, real(x), "real|none");
      expect(drawn).toEqual(folded);
    });
  }

  it("a generated exp or log", () => {
    const cases = fc.array(
      fc.oneof(
        fc.tuple(fc.constant("(exp X)"), fc.double({ min: -760, max: 760, noNaN: true })),
        fc.tuple(fc.constant("(log X)"), fc.double({ min: 1e-300, max: 1e6, noNaN: true })),
        fc.tuple(fc.constant("(log X 10.0)"), fc.double({ min: 1e-300, max: 1e6, noNaN: true })),
        fc.tuple(fc.constant("(log 7.0 X)"), fc.double({ min: 1e-6, max: 1e6, noNaN: true }).filter((b) => b !== 1)),
      ),
      { minLength: 1, maxLength: 12 },
    );
    fc.assert(
      fc.property(cases, (cases) => bothTimesMany(cases).every(([folded, drawn]) => folded === drawn)),
      { numRuns: 8 },
    );
  });

  it("a mixed color", () => {
    const [rt, v] = live(`(real t 0 (>= 0) (<= 1))
(color folded (mix #'000000' #'050505' 0.5))
(color drawn (mix #'000000' #'050505' t))`);
    rt.write(rt.id("t"), null, 0.5);
    expect(v("drawn")).toEqual(v("folded"));
  });

  it("mod of reals", () => {
    const [folded, drawn] = bothTimes((x) => `(mod ${x} 0.1)`, "5.5");
    expect(drawn).toEqual(folded);
  });
});

describe("rule same-value-at-both-times: a result past the limit", () => {
  const cases: [string, (x: string) => string, number][] = [
    ["a product of three", (x) => `(* ${x} ${x} ${x})`, 1e150],
    ["a product past the largest binary64 number", (x) => `(* ${x} ${x} ${x} 1e-310)`, 1e150],
    ["a power", (x) => `(^ ${x} 3.5)`, 1e100],
    ["exp", (x) => `(exp ${x})`, 1000],
    ["dist", (x) => `(dist [${x} 0] [(- ${x}) 0])`, 1e150],
  ];
  for (const [what, expr, x] of cases) {
    it(what, () => {
      const [rt, v] = live(`(real x 1 (>= 0)) (real folded ${expr(String(x))}) (real drawn ${expr("x")})`);
      rt.write(rt.id("x"), null, x);
      expect(v("drawn")).toBe(v("folded"));
    });
  }
});
