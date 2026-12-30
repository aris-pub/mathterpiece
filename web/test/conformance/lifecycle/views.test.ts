// Conformance tests of the rules quiet-and-live, while-quiet, quiet-pan-and-zoom, start-states,
// comes-into-view, page-ready, controls-before-ready and on-ready-trigger (docs/spec/lifecycle.md).
import { afterEach, describe, expect, it, vi } from "vitest";
import { all, el, isOff, markSeen, open, pass, pointer } from "../accessibility/shared.ts";

const modes = () => all("mtp-canvas").map((c) => c.getAttribute("data-mtp-mode"));
const press = (k = 0) => (all("mtp-canvas [data-mtp-input=switch]")[k] as HTMLElement).click();
const tap = (e: Element) => (pointer(e, "pointerdown", 0), pointer(e, "pointerup", 0), pass(0.1));

describe("rule quiet-and-live", () => {
  it("a copy of a view with an on-live is quiet at first, and one of any other view always live", () => {
    open("(real k 0) (scene s (circle c)) (canvas v s (on-live (jump k 1))) (canvas w s)", "mtp-canvas v", "mtp-canvas v", "mtp-canvas w");
    expect(modes()).toEqual(["quiet", "quiet", null]);
    press(1);
    expect(modes()).toEqual(["quiet", "live", null]);
    expect(all("mtp-canvas[name=w] [data-mtp-input]")).toEqual([]);
  });

  it("a view is quiet while every copy of it is, which its control follows", () => {
    open("(real k 0) (scene s (circle c)) (canvas v s (on-live (jump k 1))) (slider sl k (from 0) (to 9) (in v))", "mtp-canvas v", "mtp-canvas v", "mtp-slider sl");
    const folded = () => el("mtp-slider").hasAttribute("data-mtp-folded");
    expect(folded()).toBe(true);
    press(1);
    expect(folded()).toBe(false);
    press(0);
    press(1);
    expect(folded()).toBe(false);
    press(0);
    expect(folded()).toBe(true);
  });
});

describe("rules while-quiet and quiet-pan-and-zoom", () => {
  const SOURCE = "(real k 0) (real n 0) (scene s (circle c (r 1))) (canvas v (x -5) (y -5) (width 10) (height 10) (pan true) (zoom 1 9) s (on-live (jump n 1)) (on-click c (jump k (+ k 1))) (on-enter c (jump k 9)))";
  const box = () => el("mtp-canvas svg").getAttribute("viewBox");
  const wheel = () => {
    el("mtp-canvas svg").dispatchEvent(new WheelEvent("wheel", { deltaY: -300, clientX: 1, clientY: 1, ctrlKey: true, bubbles: true, cancelable: true }));
    pass(0.1);
  };

  it("a quiet copy triggers no listener, and neither pans nor zooms", () => {
    const { value } = open(SOURCE, "mtp-canvas v");
    const first = box();
    tap(el("mtp-canvas circle"));
    pointer(el("mtp-canvas circle"), "pointerenter", 0);
    wheel();
    expect([value("k"), box()]).toEqual([0, first]);
    press();
    tap(el("mtp-canvas circle"));
    expect(value("k")).toBe(1);
  });

  it("a copy that becomes quiet draws its first box again", () => {
    open(SOURCE, "mtp-canvas v");
    const first = box();
    press();
    wheel();
    expect(box()).not.toBe(first);
    press();
    pass(0.5);
    expect(box()).toBe(first);
  });
});

describe("rule start-states", () => {
  it("state 0 is the state that the on-view reaches from the state when the page opens", () => {
    const { value } = open("(real k 3) (scene s (circle c (x k))) (canvas v s (on-view (in-order (move k (to 5) (duration 1)) (move k (to 4) (duration 1)))))", "mtp-canvas v");
    expect(value("k")).toBe(3);
    markSeen(el("mtp-canvas"));
    pass(2.5);
    expect([value("k"), el("mtp-canvas").hasAttribute("data-mtp-ready")]).toEqual([4, true]);
  });
});

describe("rule comes-into-view", () => {
  let see: (k: number) => void;
  const watch = () => {
    const seen: { back: (entries: { isIntersecting: boolean; target: Element }[]) => void; target: Element }[] = [];
    vi.stubGlobal(
      "IntersectionObserver",
      class {
        constructor(private back: (entries: { isIntersecting: boolean; target: Element }[]) => void) {}
        observe(target: Element) {
          seen.push({ back: this.back, target });
        }
        unobserve() {}
        disconnect() {}
      },
    );
    see = (k) => seen.filter((s) => s.target.tagName === "MTP-CANVAS")[k]!.back([{ isIntersecting: true, target: all("mtp-canvas")[k]! }]);
  };
  afterEach(() => vi.unstubAllGlobals());

  it.each([
    ["opacity", "0"],
    ["visibility", "hidden"],
    ["display", "none"],
  ])("once part of the copy is in the viewport, and its %s is not %s", (property, value_) => {
    watch();
    const { value } = open("(real k 0) (scene s (circle c (x k))) (canvas v s (on-view (move k (to 1) (duration 1))))", "mtp-canvas v");
    pass(0.5);
    expect([value("k"), el("mtp-canvas").hasAttribute("data-mtp-seen")]).toEqual([0, false]);
    document.body.style.setProperty(property, value_);
    see(0);
    pass(0.5);
    expect(value("k")).toBe(0);
    document.body.style.removeProperty(property);
    pass(1.5);
    expect([value("k"), el("mtp-canvas").hasAttribute("data-mtp-seen")]).toEqual([1, true]);
  });
});

describe("rule before-ready", () => {
  it("the mouse pointer shows that a shape can be dragged as soon as the canvas is ready, with no change after that", () => {
    open(
      "(real k 0) (scene s (circle c (x k)) (circle d (x 5))) (canvas v s (on-drag c (as p) (move k (to p.x))) (on-view (move k (to 1) (duration 1))))",
      "mtp-canvas v",
    );
    const cursors = () => [...document.querySelectorAll<SVGElement>("mtp-canvas svg circle")].map((e) => e.style.cursor);
    expect(cursors()).toEqual(["", ""]);
    markSeen(el("mtp-canvas"));
    pass(0.5);
    expect(cursors()).toEqual(["", ""]);
    pass(1);
    expect([el("mtp-canvas").hasAttribute("data-mtp-ready"), ...cursors()]).toEqual([true, "pointer", ""]);
  });
});

describe("rule page-ready", () => {
  it("while every view that has a copy on the page is ready", () => {
    open("(real k 0) (scene s (circle c (x k))) (canvas v s (on-view (move k (to 1) (duration 1)))) (readout r f'{k}') (canvas w s (on-view (jump k 2)))", "mtp-canvas v", "mtp-readout r");
    const ready = () => el("mtp-model").hasAttribute("data-mtp-ready");
    expect([ready(), el("mtp-readout").hasAttribute("data-mtp-ready")]).toEqual([false, true]);
    markSeen(el("mtp-canvas"));
    pass(1.5);
    expect(ready()).toBe(true);
  });
});

describe("rule controls-before-ready", () => {
  const SOURCE = `(real k 0) (real other 0) (real by-way (* 2 k)) (real q 1 (>= 0)) (scene s (circle c (x by-way)) (circle d (r q)))
(canvas v c (on-view (move k (to 1) (duration 1))))
(slider s1 k (from 0) (to 9)) (slider s2 other (from 0) (to 9)) (slider s3 q (from 0) (to 9))`;
  const off = () => all("mtp-slider [data-mtp-input=thumb]").map(isOff);

  it("a control that writes to what the canvas shows cannot be used", () => {
    open(SOURCE, "mtp-canvas v", "mtp-slider s1", "mtp-slider s2", "mtp-slider s3");
    expect(off()).toEqual([true, false, false]);
    markSeen(el("mtp-canvas"));
    pass(1.5);
    expect(off()).toEqual([false, false, false]);
  });

  it("only while the canvas has a copy on the page", () => {
    open(SOURCE, "mtp-slider s1");
    expect(off()).toEqual([false]);
  });
});

describe("rule on-ready-trigger", () => {
  it("once, when the canvas becomes ready, and not once for each copy", () => {
    const { value } = open("(real k 0) (real n 0) (scene s (circle c (x k))) (canvas v s (on-view (move k (to 1) (duration 1))) (on-ready (jump n (+ n 1))))", "mtp-canvas v", "mtp-canvas v");
    markSeen(el("mtp-canvas"));
    pass(0.5);
    expect(value("n")).toBe(0);
    pass(2);
    expect(value("n")).toBe(1);
    markSeen(all("mtp-canvas")[1]!);
    pass(2);
    expect(value("n")).toBe(1);
  });

  it("when the runtime first draws a copy of a canvas that is ready when the page opens", () => {
    const { value, model } = open("(real n 0) (scene s (circle c)) (canvas v s (on-ready (jump n (+ n 1)))) (readout r f'{n}')", "mtp-readout r");
    pass(0.5);
    expect(value("n")).toBe(0);
    for (const k of [1, 2]) {
      const copy = document.createElement("mtp-canvas");
      copy.setAttribute("model", model.id);
      copy.setAttribute("name", "v");
      document.body.append(copy);
      pass(0.5);
      expect([k, value("n")]).toEqual([k, 1]);
    }
  });
});
