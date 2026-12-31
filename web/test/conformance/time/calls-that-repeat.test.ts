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
