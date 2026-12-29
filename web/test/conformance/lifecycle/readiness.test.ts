// Conformance tests of the rules canvas-ready, on-view-trigger, before-ready and mode-switch
// (docs/spec/lifecycle.md).
import { describe, expect, it } from "vitest";
import { markSeen, runtimeOf } from "../../../src/elements.ts";
import { compile } from "../compile.ts";
import { page, pass, pointer } from "../controls/shared.ts";

const SOURCE = `(real k 0) (real n 0) (real other 0)
(scene s (circle c (r 1)) (circle d (r 1) (x k)))
(canvas v (x -5) (y -5) (width 10) (height 10) (pan true) (zoom 1 10) s
  (on-view (move k (to 4) (duration 1)))
  (on-ready (jump other 1)) (on-click c (jump n (+ n 1))))`;

const COPY = '<mtp-canvas model="m" name="v"></mtp-canvas>';

function open(copies = 2, source = SOURCE) {
  const model = page(COPY.repeat(copies), compile(source));
  const rt = runtimeOf(model)!;
  const views = [...document.querySelectorAll("mtp-canvas")] as HTMLElement[];
  const v = (name: string) => rt.value(rt.id(name), null);
  return { rt, views, v, ready: () => views.map((c) => c.hasAttribute("data-mtp-ready")) };
}

describe("rule canvas-ready", () => {
  it("every copy becomes ready when the on-view ends", () => {
    const { views, ready, v } = open();
    markSeen(views[0]!);
    pass(0.5);
    expect(ready()).toEqual([false, false]);
    pass(0.7);
    expect([ready(), v("k"), v("other")]).toEqual([[true, true], 4, 1]);
  });

  it("becomes ready when a copy comes into view while the on-view may not play", () => {
    const { rt, views, ready, v } = open(1);
    rt.write(rt.id("k"), null, 2);
    markSeen(views[0]!);
    pass(0.2);
    expect([ready(), v("k")]).toEqual([[true], 2]);
  });

  it("becomes ready when a copy comes into view while the active of the on-view is false", () => {
    const { views, ready, v } = open(1, SOURCE.replace("(duration 1))", "(duration 1)) (active false)"));
    markSeen(views[0]!);
    pass(0.2);
    expect([ready(), v("k")]).toEqual([[true], 0]);
  });

  it("a canvas with no on-view is ready when the page opens", () => {
    const { ready } = open(1, "(scene s (circle c (r 1))) (canvas v s)");
    expect(ready()).toEqual([true]);
  });
});

describe("rule on-view-trigger", () => {
  it("is triggered once when two copies come into view at once", () => {
    const { views, v } = open(2);
    markSeen(views[0]!);
    markSeen(views[1]!);
    pass(0.5);
    // One that started again would move more slowly from where it was.
    expect(v("k")).toBeCloseTo(2);
    pass(0.6);
    expect(v("k")).toBe(4);
  });

  it("a copy that comes into view later triggers nothing", () => {
    const { rt, views, v } = open();
    markSeen(views[0]!);
    pass(1.5);
    rt.write(rt.id("k"), null, 0);
    markSeen(views[1]!);
    pass(1.5);
    expect(v("k")).toBe(0);
  });
});

describe("rule before-ready", () => {
  it("triggers no listener, pans nothing and zooms nothing before the canvas is ready", () => {
    const { views, v } = open(1);
    const svg = views[0]!.querySelector("svg")!;
    const circle = views[0]!.querySelector("circle")!;
    const box = svg.getAttribute("viewBox");
    pointer(circle, "pointerdown", 0);
    pointer(circle, "pointerup", 0);
    pointer(svg, "pointerdown", 100, 100);
    pointer(svg, "pointermove", 200, 150);
    pointer(svg, "pointerup", 200, 150);
    svg.dispatchEvent(new WheelEvent("wheel", { deltaY: -200, bubbles: true, cancelable: true }));
    pass(0.2);
    expect([v("n"), svg.getAttribute("viewBox")]).toEqual([0, box]);
    markSeen(views[0]!);
    pass(1.5);
    pointer(circle, "pointerdown", 0);
    pointer(circle, "pointerup", 0);
    pass(0.1);
    expect(v("n")).toBe(1);
  });
});

describe("rule mode-switch", () => {
  const QUIET = `(real k 0) (real q 0) (scene s (circle c (r 1)))
(canvas v s (on-live (jump k (+ k 1))) (on-quiet (jump q (+ q 1))))`;

  it("a press on the switch of one copy changes the mode of that copy only", () => {
    const { views, v } = open(2, QUIET);
    const quiet = () => views.map((c) => c.getAttribute("data-mtp-mode") === "quiet");
    expect(quiet()).toEqual([true, true]);
    (views[0]!.querySelector("[data-mtp-input=switch]") as HTMLElement).click();
    pass(0.1);
    expect([quiet(), v("k"), v("q")]).toEqual([[false, true], 1, 0]);
    (views[1]!.querySelector("[data-mtp-input=switch]") as HTMLElement).click();
    pass(0.1);
    expect([quiet(), v("k")]).toEqual([[false, false], 2]);
    (views[0]!.querySelector("[data-mtp-input=switch]") as HTMLElement).click();
    pass(0.1);
    expect([quiet(), v("q")]).toEqual([[true, false], 1]);
  });
});
