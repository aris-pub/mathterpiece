// Conformance tests of a movement that a function which calls itself evaluates to, with the number of
// its steps known only while drawing (docs/spec/evaluation.md, rule call-depth-proof, and
// docs/spec/time.md).
import { describe, expect, it } from "vitest";
import { runtimeOf } from "../../../src/elements.ts";
import { el, input, markSeen, open, pass } from "../accessibility/shared.ts";

const near = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e6) / 1e6 + 0 : Array.isArray(v) ? v.map(near) : v);

function figure(source: string, ...elements: string[]) {
  const o = open(source, ...elements);
  const rt = runtimeOf(o.model)!;
  return { ...o, rt, get: (name: string, attr: string | null = null) => near(rt.value(rt.id(name), attr)) };
}

const START = "(real z 0) (list[int] seen {}) (int n 3 (>= 0) (<= 9)) ";
const press = () => input("mtp-button", "button").click();

describe("rule with-lag-signature: a movement group whose last member is a call of the same function", () => {
  const SOURCE = `${START}(func[movement|none] f ((int i)) (if (<= i 0) none
  (in-order (move z (to i) (duration 1)) (jump seen (joined seen {i})) (f (- i 1)))))
(button b (in-order (f n) (jump z 100)))`;

  it("plays one step for each call, as many as the variable gives at the press", () => {
    const f = figure(SOURCE, "mtp-button b");
    press();
    pass(1.5);
    expect([f.get("z"), f.get("seen")]).toEqual([2.5, [3]]);
    pass(1);
    expect(f.get("seen")).toEqual([3, 2]);
    pass(0.6);
    expect([f.get("z"), f.get("seen")]).toEqual([100, [3, 2, 1]]);
  });

  it("reads the variable again at the next press", () => {
    const f = figure(SOURCE, "mtp-button b");
    f.write("n", 1);
    press();
    pass(1.1);
    expect([f.get("z"), f.get("seen")]).toEqual([100, [1]]);
    f.write("n", 0);
    f.write("z", 5);
    press();
    pass(0.1);
    expect([f.get("z"), f.get("seen")]).toEqual([100, [1]]);
  });

  it("two calls in each step", () => {
    const f = figure(
      `${START}(func[movement] f ((int i)) (if (<= i 0) (jump z (+ z 1)) (in-order (f (- i 1)) (f (- i 1))))) (button b (f n))`,
      "mtp-button b",
    );
    press();
    pass(0.1);
    expect(f.get("z")).toBe(8);
    f.write("n", 5);
    press();
    pass(0.1);
    expect(f.get("z")).toBe(40);
  });
});

describe("rule step-read: a play whose steps call a function that calls itself", () => {
  it("reads its step from the containers that the function writes", () => {
    const f = figure(
      `(real k 0) (int n 2 (>= 0) (<= 9)) (func[movement] f ((int i) (real x)) (if (<= i 0) (move k (to x) (duration 1)) (f (- i 1) (+ x 1))))
(play p (in-order (f n 1) (f n 5)))`,
      "mtp-play p",
    );
    expect(f.get("p", "step")).toBe(0);
    f.write("k", 3);
    expect(f.get("p", "step")).toBe(1);
    f.write("k", 7);
    expect(f.get("p", "step")).toBe(2);
    f.write("k", 4);
    expect(f.get("p", "step")).toBe(0);
  });
});

describe("rule on-view-trigger: an on-view that calls a function that calls itself", () => {
  const SOURCE = `(real k 0) (int n 2 (>= 0) (<= 9)) (scene s (circle c (x k)))
(func[movement] f ((int i)) (if (<= i 0) (move k (to 5) (duration 1)) (f (- i 1))))
(animation a () (f n)) (canvas v (x -9) (y -9) (width 18) (height 18) s (on-view (a)))`;

  it.each([
    [0, 5],
    [2, 2],
  ])("with %s in what the function writes when the canvas comes into view", (before, after) => {
    const f = figure(SOURCE, "mtp-canvas v");
    f.write("k", before);
    markSeen(el("mtp-canvas"));
    pass(1.1);
    expect(f.get("k")).toBe(after);
  });
});

describe("rule mtpc-functions: a function with one entry for each combination of shapes and times", () => {
  const SHAPES = "(int k 3 (>= 0) (<= 3)) (bool on true) (scene s (circle c (r 1)) (circle d (r 1)))\n";
  const WRITES = `${SHAPES}(func[movement] f ((int n) (circle w)) (if (<= n 0) (move w.r (to 2)) (f (- n 1) w)))\n`;

  it("writes to the shape that is the argument", () => {
    const f = figure(`${WRITES}(button b (f k c))`, "mtp-button b");
    press();
    pass(0.1);
    expect([f.get("c", "r"), f.get("d", "r")]).toEqual([2, 1]);
  });

  it.each([
    [3, [1, 5]],
    [2, [5, 1]],
    [0, [5, 1]],
  ])("with two shapes that change places in each step, and %s steps", (k, radii) => {
    const f = figure(
      `${SHAPES}(func[movement] f ((int n) (circle v) (circle w) ((real (>= 0)) t))
  (if (<= n 0) (move v.r (to 5) (duration (* 2 t))) (f (- n 1) w v t)))
(button b (f k c d 1))`,
      "mtp-button b",
    );
    f.write("k", k);
    press();
    pass(1);
    expect([f.get("c", "r"), f.get("d", "r")]).toEqual(radii.map((r) => (r + 1) / 2));
    pass(1.1);
    expect([f.get("c", "r"), f.get("d", "r")]).toEqual(radii);
  });

  it("starts the next member after the duration that the argument gives", () => {
    const f = figure(
      `${SHAPES}(func[movement] f ((int n) (circle w) ((real (>= 0)) t)) (if (<= n 0) (move w.r (to 2) (duration t)) (f (- n 1) w t)))
(button b (in-order (f k c 1) (f k d 3)))`,
      "mtp-button b",
    );
    press();
    pass(1);
    expect([f.get("c", "r"), f.get("d", "r")]).toEqual([2, 1]);
    pass(1.5);
    expect(f.get("d", "r")).toBe(1.5);
    pass(1.6);
    expect(f.get("d", "r")).toBe(2);
  });

  it("plays a function written in place that writes to its parameter", () => {
    const f = figure(
      `${SHAPES}(func[movement] run ((int n) (func[circle movement] p) (circle w)) (if (<= n 0) (p w) (run (- n 1) p w)))
(button b (run k (fn ((circle y)) (move y.r (to 4))) d))`,
      "mtp-button b",
    );
    press();
    pass(0.1);
    expect([f.get("c", "r"), f.get("d", "r")]).toEqual([1, 4]);
  });

  it("plays a time that changes at each step, when the number of steps is known", () => {
    const f = figure(
      `(real k 0) (real j 0) (func[movement] f ((int n) ((real (>= 0)) t))
  (if (<= n 0) (move k (to 1) (duration t)) (in-order (move j (to n) (duration t)) (f (- n 1) (/ t 2)))))
(button b (f 2 2))`,
      "mtp-button b",
    );
    press();
    pass(1);
    expect([f.get("j"), f.get("k")]).toEqual([1, 0]);
    pass(1.5);
    expect([f.get("j"), f.get("k")]).toEqual([1.5, 0]);
    pass(0.75);
    expect([f.get("j"), f.get("k")]).toEqual([1, 0.5]);
    pass(0.3);
    expect([f.get("j"), f.get("k")]).toEqual([1, 1]);
  });

  it("passes on the value of a parameter that a function written in place reads", () => {
    const f = figure(
      `${SHAPES}(func[movement] run ((int n) (func[circle movement] p) (circle w)) (if (<= n 0) (p w) (run (- n 1) p w)))
(func[movement] go ((int m) (real a)) (if (<= m 0) (run k (fn ((circle y)) (move y.r (to a))) d) (go (- m 1) (+ a 1))))
(button b (go k 4))`,
      "mtp-button b",
    );
    press();
    pass(0.1);
    expect([f.get("c", "r"), f.get("d", "r")]).toEqual([1, 7]);
    f.write("k", 1);
    press();
    pass(0.1);
    expect(f.get("d", "r")).toBe(5);
  });

  it("keeps the value of each step in a function that wraps the one before", () => {
    const f = figure(
      `${SHAPES}(list[int] seen {}) (func[movement] run ((int n) (func[circle movement] p) (circle w))
  (if (<= n 0) (p w) (run (- n 1) (fn ((circle y)) (in-order (jump seen (joined seen {n})) (p y))) w)))
(button b (run k (fn ((circle y)) (move y.r (to 4))) d))`,
      "mtp-button b",
    );
    press();
    pass(0.1);
    expect([f.get("seen"), f.get("d", "r")]).toEqual([[1, 2, 3], 4]);
  });

  it("is one function in =, also with several entries", () => {
    const f = figure(
      `${WRITES}(func[movement] h ((int n) (circle w)) (move w.x (to n)))
(bool same (= (if on f h) f)) (button b (in-order (f k c) (f k d)))`,
      "mtp-button b",
    );
    expect(f.get("same")).toBe(true);
    f.write("on", false);
    expect(f.get("same")).toBe(false);
    press();
    pass(0.1);
    expect([f.get("c", "r"), f.get("d", "r")]).toEqual([2, 2]);
  });
});
