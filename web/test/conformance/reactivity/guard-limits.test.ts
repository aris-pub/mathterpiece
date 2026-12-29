// Conformance tests of the rule guard-limits (docs/spec/reactivity.md).
import { describe, expect, it } from "vitest";
import { Drags } from "../../../src/drag.ts";
import { live } from "../compile.ts";
import { compile } from "../compile.ts";
import { page, pass, valueOf } from "../controls/shared.ts";

const press = () => (document.querySelector("mtp-button [data-mtp-input=button]") as HTMLElement).click();

describe("rule guard-limits", () => {
  it("a guard on the x of a shape limits a write to its pos", () => {
    const [rt, v] = live("(scene s (circle c (r 1))) (canvas v s (on-drag c c.pos (<= c.x 5) (>= c.y -1)))");
    const drags = new Drags(rt);
    drags.grab(rt.id("c"), [0, 0]);
    drags.move([8, 3]);
    expect(v("c", "pos")).toEqual([5, 3]);
    drags.move([2, -4]);
    expect(v("c", "pos")).toEqual([2, -1]);
  });

  it("a guard on shift-x limits a movement of the shift", () => {
    const model = page(
      '<mtp-button model="m" name="b"></mtp-button>',
      compile("(scene s (circle c (r 1))) (button b (move c.shift (to [9 9]) (duration 1)) (<= c.shift-x 4)) (point p c.shift)"),
    );
    press();
    pass(1.2);
    expect(valueOf(model, "p")).toEqual([4, 9]);
  });

  it("evaluates the limit at each write", () => {
    const model = page('<mtp-button model="m" name="b"></mtp-button>', compile("(real k 0) (real m 1) (button b (at-once (move m (to 3) (duration 1)) (move k (to 10) (duration 1))) (<= k m))"));
    press();
    pass(0.5);
    expect(valueOf(model, "k") as number).toBeLessThanOrEqual(2.1);
    pass(0.7);
    expect(valueOf(model, "k")).toBe(3);
  });

  it("limits only the writes of its own writer", () => {
    const [rt, v] = live("(real k 0) (slider a k (from 0) (to 10) (<= k 5)) (slider b k (from 0) (to 10))");
    rt.write(rt.id("k"), null, 8);
    expect(v("k")).toBe(8);
  });
});
