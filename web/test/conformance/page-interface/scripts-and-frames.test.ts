// Conformance tests of the rules script-reads-values, canvas-frame and pan-and-zoom-gestures
// (docs/spec/page-interface.md) and live-model-access (docs/spec/world-model.md).
import { describe, expect, it } from "vitest";
import { Runtime } from "../../../src/runtime.ts";
import { runtimeOf } from "../../../src/elements.ts";
import { compile } from "../compile.ts";
import { page, pointer } from "../controls/shared.ts";

/** Every value that a script can reach from an element by its properties. */
function reached(el: object): unknown[] {
  const out: unknown[] = [];
  for (let o: object | null = el; o && o !== HTMLElement.prototype; o = Object.getPrototypeOf(o)) {
    for (const name of [...Object.getOwnPropertyNames(o), ...Object.getOwnPropertySymbols(o)]) {
      try {
        out.push((el as Record<string | symbol, unknown>)[name]);
      } catch {}
    }
  }
  return out;
}

describe("rules script-reads-values and live-model-access", () => {
  it("no property of an element leads a script to the live model", () => {
    const model = page(
      '<mtp-canvas model="m" name="v"></mtp-canvas><mtp-slider model="m" name="w"></mtp-slider>',
      compile("(real k 0) (scene s (circle c (r 1))) (canvas v s) (slider w k (from 0) (to 1))"),
    );
    expect(runtimeOf(model)).toBeTruthy();
    for (const el of [model, ...document.querySelectorAll("mtp-canvas, mtp-slider")]) {
      expect(reached(el).filter((x) => x instanceof Runtime), el.tagName).toEqual([]);
    }
  });
});

describe("rule canvas-frame", () => {
  const drawn = (frame: string) => {
    page('<mtp-canvas model="m" name="v"></mtp-canvas>', compile(`(scene s (circle c (r 1) (pos [3 0]))) (canvas v (x 0) (y 0) (width 10) (height 10) ${frame} s)`));
    const svg = document.querySelector("mtp-canvas svg")!;
    const m = (svg.querySelector("circle")!.parentElement!.getAttribute("transform") ?? "").match(/-?[\d.e-]+/g)!.map(Number);
    const [a, b, c, d, e, f] = m as [number, number, number, number, number, number];
    const el = svg.querySelector("circle")!;
    const [x, y] = [Number(el.getAttribute("cx")), Number(el.getAttribute("cy"))];
    return { box: svg.getAttribute("viewBox"), at: [a * x + c * y + e, -(b * x + d * y + f)].map((n) => Math.round(n * 1e9) / 1e9 + 0) };
  };

  it("applies about the point [0 0], and leaves the box as it is", () => {
    const plain = drawn("");
    expect(plain.at).toEqual([3, 0]);
    expect(drawn("(rotate 90)")).toEqual({ box: plain.box, at: [0, 3] });
    expect(drawn("(scale-x 2) (scale-y 2) (shift [1 1])")).toEqual({ box: plain.box, at: [7, 1] });
  });
});

describe("rule pan-and-zoom-gestures", () => {
  const box = () => document.querySelector("mtp-canvas svg")!.getAttribute("viewBox")!.split(" ").map(Number);

  it("pans a canvas with no zoom, with no limit, and a double click draws the first box again", () => {
    page('<mtp-canvas model="m" name="v"></mtp-canvas>', compile("(scene s (circle c (r 1))) (canvas v (x 0) (y 0) (width 10) (height 10) (pan true) s)"));
    const svg = document.querySelector("mtp-canvas svg")!;
    const first = box();
    pointer(svg, "pointerdown", 0, 0);
    pointer(svg, "pointermove", 5000, 0);
    pointer(svg, "pointerup", 5000, 0);
    expect(box()[0]).toBeLessThan(first[0]! - 50);
    svg.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect(box()).toEqual(first);
  });

  it("neither pans nor zooms a canvas that does not say so", () => {
    page('<mtp-canvas model="m" name="v"></mtp-canvas>', compile("(scene s (circle c (r 1))) (canvas v (x 0) (y 0) (width 10) (height 10) s)"));
    const svg = document.querySelector("mtp-canvas svg")!;
    const first = box();
    pointer(svg, "pointerdown", 0, 0);
    pointer(svg, "pointermove", 100, 0);
    svg.dispatchEvent(new WheelEvent("wheel", { deltaY: -500, bubbles: true, cancelable: true }));
    expect(box()).toEqual(first);
  });
});
