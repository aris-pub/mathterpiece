// Conformance tests of the rules drawing-instants, movement-value, absent-target, list-ends,
// ends-read-at-start, movement-duration, movement-signatures and start-times-fixed (docs/spec/time.md).
import { describe, expect, it } from "vitest";
import { runtimeOf } from "../../../src/elements.ts";
import { input, open, pass } from "../accessibility/shared.ts";

const near = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e6) / 1e6 + 0 : Array.isArray(v) ? v.map(near) : v);

/** A button b that starts an effect. */
function figure(source: string) {
  const o = open(source, "mtp-button b");
  const rt = runtimeOf(o.model)!;
  return { ...o, rt, get: (name: string, attr: string | null = null) => near(rt.value(rt.id(name), attr)), start: () => input("mtp-button", "button").click() };
}

describe("rule drawing-instants", () => {
  it("writes when the writer is triggered, and then once before each frame", () => {
    const f = figure("(real k 5) (button b (move k (from 1) (to 2) (duration 1)))");
    const seen: unknown[] = [];
    f.rt.onChange(() => seen.push(f.get("k")));
    f.start();
    expect(seen.at(-1)).toBe(1);
    const n = seen.length;
    pass(0.2, 0.1);
    expect(seen.slice(n)).toEqual([1.1, 1.2]);
  });
});

describe("rule movement-value", () => {
  it("P(X0, X1, E(p)), with the ends as they are when it starts", () => {
    const f = figure("(real k 2) (real end 10) (button b (move k (to end) (duration 2) (ease (fn t (* t t)))))");
    f.start();
    pass(1);
    expect(f.get("k")).toBe(4);
    f.write("end", 100);
    pass(1);
    expect(f.get("k")).toBe(10);
    f.write("k", 3);
    pass(1);
    expect(f.get("k")).toBe(3);
  });

  it("its path", () => {
    const f = figure("(point p [0 0]) (button b (move p (to [2 0]) (duration 2) (path (fn (a b t) [(lerp a.x b.x t) t]))))");
    f.start();
    pass(1);
    expect(f.get("p")).toEqual([1, 0.5]);
  });

  it("a movement of duration 0 writes the to once, without its ease and its path", () => {
    const f = figure("(real k 2) (button b (move k (to 9) (duration 0) (ease (fn t 0)) (path (fn (a b t) a))))");
    f.start();
    expect(f.get("k")).toBe(9);
  });

  it("writes nothing before it starts", () => {
    const f = figure("(real k 0) (button b (in-order (wait 1) (move k (from 5) (to 6) (duration 1))))");
    f.start();
    pass(0.9);
    expect(f.get("k")).toBe(0);
    pass(0.1);
    expect(f.get("k")).toBe(5);
  });
});

describe("rule absent-target", () => {
  it("writes to nothing, even when the shape comes to exist while the movement runs", () => {
    const f = figure("(bool on false) (scene s (circle|none c (r 1)) (exists-when c on)) (button b (move c.r (to 5) (duration 1)))");
    f.start();
    pass(0.5);
    f.write("on", true);
    pass(1);
    expect(f.get("c", "r")).toBe(1);
    f.start();
    pass(1.1);
    expect(f.get("c", "r")).toBe(5);
  });
});

describe("rule list-ends", () => {
  it("lists of one length move item by item, and of two lengths go to the end at once", () => {
    const f = figure("(list[real] xs {0 10}) (list[real] ys {0 10}) (button b (at-once (move xs (to {4 20}) (duration 1)) (move ys (to {1 2 3}) (duration 1))))");
    f.start();
    expect(f.get("ys")).toEqual([1, 2, 3]);
    pass(0.5);
    expect([f.get("xs"), f.get("ys")]).toEqual([
      [2, 15],
      [1, 2, 3],
    ]);
  });
});

describe("rule ends-read-at-start", () => {
  it("movements that start together read before any of them writes", () => {
    const f = figure("(real k 1) (real j 2) (button b (at-once (jump k j) (jump j k)))");
    f.start();
    expect([f.get("k"), f.get("j")]).toEqual([2, 1]);
  });

  it("a movement reads what those before it wrote for the time when it starts", () => {
    const f = figure("(real k 0) (real j 0) (button b (at-once (move k (to 10) (duration 1) (ease (fn t t))) (in-order (wait 0.33) (jump j k))))");
    f.start();
    // The frames come at 0.3 and at 0.4, and the jump starts at 0.33.
    pass(0.4, 0.1);
    expect(f.get("j")).toBe(3.3);
  });
});

describe("rule movement-duration", () => {
  it.each<[string, number | null]>([
    ["(move k (to 1) (duration 2))", 2],
    ["(in-order (move k (to 1) (duration 2)) (wait 0.5))", 2.5],
    ["(at-once (move k (to 1) (duration 2)) (move j (to 1) (duration 3)))", 3],
    ["(in-order (rounds 3) (move k (to 1) (duration 2)))", 6],
    ["(in-order (rounds none) (move k (to 1) (duration 2)))", null],
  ])("%s", (movement, seconds) => {
    const f = figure(`(real k 0) (real j 0) (real|none d (. ${movement} 'duration')) (button b ${movement})`);
    expect(f.get("d")).toBe(seconds);
  });
});

describe("rule movement-signatures", () => {
  it.each<[string, string, unknown]>([
    ["(move k (to 1))", "m.name", null],
    ["grow", "(= m.name 'grow')", true],
    ["(move k (to 1))", "(= m m)", true],
    ["(move k (to 1))", "(= m none)", false],
    ["(move k (to 1) (duration 2))", "(if (= m.name none) m.duration 0)", 2],
  ])("a let name bound to %s, read as %s", (movement, read, value) => {
    const before = "(real k 0) (movement grow k (to 2)) (button b grow)";
    expect(figure(`${before} (real|string|bool|none n (let ((m ${movement})) ${read}))`).get("n")).toBe(value);
    expect(figure(`${before} (let ((m ${movement})) (real|string|bool|none n ${read}))`).get("n")).toBe(value);
  });

  it("a control plays the movement that a let around it binds", () => {
    const f = figure("(real k 0) (let ((m (move k (to (+ k 1)) (duration 1)))) (button b (in-order m (wait m.duration) m)))");
    f.start();
    pass(1);
    expect(f.get("k")).toBe(1);
    pass(1);
    expect(f.get("k")).toBe(1);
    pass(1);
    expect(f.get("k")).toBe(2);
  });
});

describe("rule start-times-fixed", () => {
  it("a write that is rejected changes no start", () => {
    // While the slider holds k, the movement of k is rejected, and that of j still starts at 1.
    const f = open("(real k 0) (real j 0) (slider s k (from 0) (to 9)) (button b (in-order (move k (to 1) (duration 1)) (move j (to 1) (duration 1))))", "mtp-button b", "mtp-slider s");
    const thumb = input("mtp-slider", "thumb");
    thumb.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, clientX: 0, pointerId: 1, button: 0 }));
    input("mtp-button", "button").click();
    pass(1.5);
    expect(near(f.value("j"))).toBe(0.5);
  });
});
