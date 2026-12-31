// What the rule point-writes (docs/spec/evaluation.md) makes of controls, of drags and of an on-show. The
// movements are in tests/conformance/evaluation/test_point_writes.py.
import { describe, expect, it } from "vitest";
import { type MtpCanvas, runtimeOf } from "../../../src/elements.ts";
import { el, open, pass } from "../accessibility/shared.ts";
import { input, key, place, press } from "../controls/shared.ts";

const near = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e6) / 1e6 + 0 : Array.isArray(v) ? v.map(near) : v);
const GROUP = "(scene s (circle d (x 1) (y 2)) (group g (shift [5 0]) (circle c (x -4)))) (point w c.pos) ";

function figure(source: string, element: string) {
  const o = open(source, element);
  const rt = runtimeOf(o.model)!;
  return { ...o, rt, at: (name: string, attr: string | null = null) => near(rt.value(rt.id(name), attr)) };
}

describe("rule point-writes: controls", () => {
  it("a slider shows and writes the coordinate as a view reads it", () => {
    const f = figure(`${GROUP}(slider k c.x (from 0) (to 10) (step 1))`, "mtp-slider k");
    const thumb = input("mtp-slider", "thumb");
    expect(thumb.getAttribute("aria-valuenow")).toBe("1");
    key(thumb, "ArrowRight");
    expect([f.at("w"), f.at("c", "x"), thumb.getAttribute("aria-valuenow")]).toEqual([[2, 0], -3, "2"]);
    place(input("mtp-slider", "track"), 0, 0, 100, 10);
    press(input("mtp-slider", "track"), 100, 5);
    expect([f.at("w"), f.at("c", "x")]).toEqual([[10, 0], 5]);
  });

  it("a number field shows and writes it, and its guard limits it", () => {
    const f = figure(`${GROUP}(number-field k c.x (step 1) (<= c.x 1.5))`, "mtp-number-field k");
    input("mtp-number-field", "plus").click();
    expect([f.at("w"), f.at("c", "x")]).toEqual([[1.5, 0], -3.5]);
  });

  it("an option of a select is chosen while a view reads its point", () => {
    const f = figure(`${GROUP}(select k c.pos (opt [1 0] 'here') (opt d.pos 'there'))`, "mtp-select k");
    const options = () => [...el("mtp-select").querySelectorAll('[aria-checked="true"], [aria-selected="true"], option:checked')].map((x) => x.textContent?.trim());
    expect(options()).toEqual(["here"]);
    f.rt.write(f.rt.id("c"), "x", 0);
    pass(0.05);
    expect(options()).toEqual([]);
  });
});

describe("rule point-writes: an on-show", () => {
  it("moves the stand-in from the position of a shape outside its group", () => {
    const f = figure(
      "(bool on false) (scene s (circle z) (group g (shift [5 0]) (circle c (x 0))))" +
        " (canvas v z (when on c) (on-show c (at-once (move c.pos (from z.pos) (to c.pos) (duration 1))" +
        " (move c.drawn (from 0) (to c.drawn) (duration 1)) (move c.opacity (from 0) (to c.opacity) (duration 1)))))",
      "mtp-canvas v",
    );
    const view = el("mtp-canvas") as MtpCanvas;
    f.write("on", true);
    pass(0.45);
    // From [0 0] of the scene, which is [-5 0] in g, to [0 0] in g.
    expect(near(view.drawnAs(f.rt.id("c"), "x"))).toBe(-2.5);
  });
});
