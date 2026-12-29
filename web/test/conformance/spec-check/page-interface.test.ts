// Rules of docs/spec/page-interface.md, checked from the text of the spec alone.
import { describe, expect, it } from "vitest";
import { all, el, input, markSeen, open, pass, pointer } from "../accessibility/shared.ts";
import { place } from "../controls/shared.ts";

const box = (canvas = "mtp-canvas") => el(`${canvas} svg`).getAttribute("viewBox")!.split(" ").map(Number);
const near = (got: number[], want: number[]) => {
  expect(got.length).toBe(want.length);
  got.forEach((v, i) => expect(v, `${got} against ${want}`).toBeCloseTo(want[i]!, 6));
};
/** The page state of an element, as an object. */
const state = (e: Element) =>
  Object.fromEntries([...e.attributes].filter((a) => a.name.startsWith("data-mtp-")).map((a) => [a.name.slice(9), a.value]));

describe("Rule canvas-fit and Rule canvas-fit-empty", () => {
  it.each([
    ["(line l (from [0 0]) (to [10 0]))", [-0.5, -0.5, 11, 1]],
    ["(circle c (x 3) (y 1) (r 0))", [-7, -11, 20, 20]],
    ["(circle|none c) (exists-when c false)", [-10, -10, 20, 20]],
    ["(circle c (x 1) (y 5) (r 0)) (circle d (x 1) (y 5) (r 0))", [-9, -15, 20, 20]],
  ])("%s", (shapes, want) => {
    open(`(scene s ${shapes}) (canvas v s)`, "mtp-canvas v");
    near(box(), want);
  });

  it.fails("FAULT page-22: a copy that has no size on screen keeps its first fitted box, and does not draw the fitted box of each moment", () => {
    const p = open("(real k 1 (>= 0)) (scene s (circle c (r k))) (canvas v s)", "mtp-canvas v");
    near(box(), [-1.1, -1.1, 2.2, 2.2]);
    p.write("k", 10);
    near(box(), [-11, -11, 22, 22]);
  });
});

describe("Rule canvas-view-box", () => {
  it("follows its four arguments", () => {
    const p = open("(real a -3) (scene s (circle c)) (canvas v (x a) (y -2) (width 6) (height (+ 5 (* a (/ 1 3)))) (rotate 90) s)", "mtp-canvas v");
    near(box(), [-3, -2, 6, 4]);
    p.write("a", 0);
    near(box(), [0, -3, 6, 5]);
  });
});

describe("Rule pan-and-zoom-gestures and Rule canvas-pan-and-zoom", () => {
  const FIG = (args: string) => `(scene s (circle c (r 1)) (circle d (x 3) (r 1))) (canvas v (x -5) (y -5) (width 10) (height 10) ${args} s (on-drag d d.pos))`;
  const wheel = (dy: number, x = 0, y = 0) => el("mtp-canvas svg").dispatchEvent(new WheelEvent("wheel", { deltaY: dy, clientX: x, clientY: y, bubbles: true, cancelable: true }));
  it.each([
    ["(zoom 1 10)", 1, 10],
    ["(zoom 0.5 1)", 0.5, 1],
    ["(zoom 0.25 4)", 0.25, 4],
  ])("%s ends at its two ends", (zoom, lo, hi) => {
    open(FIG(zoom), "mtp-canvas v");
    for (let i = 0; i < 40; i++) wheel(-500);
    near([box()[2]!], [10 / hi]);
    for (let i = 0; i < 80; i++) wheel(500);
    near([box()[2]!], [10 / lo]);
    el("mtp-canvas svg").dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    near(box(), [-5, -5, 10, 10]);
  });

  it("a press on a shape that is not dragged pans, and one that drags a shape does not", () => {
    open(FIG("(pan true)"), "mtp-canvas v");
    const [c, d] = all("mtp-canvas circle");
    const go = (e: Element) => {
      pointer(e, "pointerdown", 0, 0);
      pointer(e, "pointermove", 64, 0);
      pointer(e, "pointerup", 64, 0);
    };
    go(c!);
    const panned = box();
    expect(panned[0]).toBeLessThan(-5);
    near(panned.slice(2), [10, 10]);
    go(d!);
    near(box(), panned);
  });

  it("two fingers zoom by the change of the distance between them", () => {
    open(FIG("(zoom 0.1 10)"), "mtp-canvas v");
    const svg = el("mtp-canvas svg");
    place(svg, 0, 0, 100, 100);
    const f = (type: string, id: number, x: number) => pointer(svg, type, x, 50, { pointerType: "touch", pointerId: id, isPrimary: id === 1 });
    f("pointerdown", 1, 40);
    f("pointerdown", 2, 60);
    f("pointermove", 1, 30);
    f("pointermove", 2, 70);
    near([box()[2]!], [5]);
  });
});

describe("Rule page-state and Rule page-state-attributes", () => {
  const SRC = `(real k 0) (bool on true) (scene s (circle c)) (canvas v s (on-live (jump k 1))) (canvas w s) (readout r 'a')
    (slider z k (from 0) (to 1) (active on)) (toggle t on) (number-field n k (buttons false) (typing false)) (text-field x tx) (play p (in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)))) (stepper q (in-order (jump k 1) (jump k 2)))`.replace("(real k 0)", "(real k 0) (string tx '')");
  it("each element has the attributes of its row, and no other", () => {
    const p = open(SRC, "mtp-canvas v", "mtp-canvas w", "mtp-readout r", "mtp-slider z", "mtp-toggle t", "mtp-number-field n", "mtp-text-field x", "mtp-play p", "mtp-stepper q");
    const s = (name: string) => state(el(`[name=${name}]`));
    expect(state(el("mtp-model"))).toEqual({ ready: "" });
    expect(["v", "w", "r", "z", "t", "n", "x"].map(s)).toEqual([{ ready: "", mode: "quiet" }, { ready: "" }, { ready: "" }, {}, {}, {}, {}]);
    expect([s("p"), s("q")]).toEqual([{ step: "0", exploring: "" }, { step: "0", exploring: "" }]);
    p.write("on", false);
    expect(s("z")).toEqual({ inactive: "" });
    p.write("k", 1);
    expect([s("p"), s("q")]).toEqual([{ step: "1" }, { step: "1" }]);
    input("mtp-canvas[name=v]", "switch").click();
    expect(s("v")).toEqual({ ready: "", mode: "live" });
    markSeen(el("[name=w]"));
    expect(s("w")).toEqual({ ready: "", seen: "" });
  });

  it("one event at each change of the page state, and none when nothing changes", () => {
    const p = open(SRC, "mtp-slider z", "mtp-number-field n", "mtp-play p");
    const events: string[] = [];
    document.body.addEventListener("mtp-state", (e) => events.push((e.target as Element).getAttribute("name")!));
    p.write("on", false);
    p.write("on", false);
    expect(events).toEqual(["z"]);
    p.write("on", true);
    events.length = 0;
    input("mtp-play", "button").click();
    pass(0.1);
    // From explore mode at step 0 to playing at step 1.
    expect(state(el("mtp-play"))).toEqual({ step: "1", playing: "" });
    expect(events).toEqual(["p"]);
  });
});

describe("Rule page-state-attributes: held", () => {
  const SRC = "(real k 0) (angle a 0) (number-field n k (buttons false) (typing false)) (slider s k (from 0) (to 1)) (dial d a)";
  const held = (tag: string, part: string) => {
    open(SRC, "mtp-number-field n", "mtp-slider s", "mtp-dial d");
    const states = [el(tag).hasAttribute("data-mtp-held")];
    pointer(input(tag, part), "pointerdown", 0);
    states.push(el(tag).hasAttribute("data-mtp-held"));
    pointer(window as unknown as Element, "pointerup", 0);
    states.push(el(tag).hasAttribute("data-mtp-held"));
    return states;
  };
  it.each([["mtp-slider", "track"], ["mtp-slider", "thumb"], ["mtp-dial", "ring"], ["mtp-dial", "thumb"]])("%s, from a press on its %s to the release", (tag, part) => {
    expect(held(tag, part)).toEqual([false, true, false]);
  });
  it.fails.each(["scrub", "value"])("FAULT page-23: a number field is not held from a press on its %s, but only from the first step of the drag", (part) => {
    expect(held("mtp-number-field", part)).toEqual([false, true, false]);
  });
});

describe("Rule mtpc-exists: an on-show that a copy of a foreach makes", () => {
  it.each([[0, 1], [1, 0]])("with %i copies, the shape that comes in has the opacity %i at first", (n, opacity) => {
    const p = open(
      `(int n ${n} (>= 0) (<= 1)) (bool f false) (scene s (circle a)) (canvas v (when f a) (foreach i n (on-show a (at-once (move a.drawn (to 1) (duration 1)) (move a.opacity (to 1) (duration 1))))))`,
      "mtp-canvas v",
    );
    p.write("f", true);
    expect(Number(el("mtp-canvas circle").getAttribute("opacity"))).toBeCloseTo(opacity, 0);
    pass(1.2);
    expect(el("mtp-canvas circle").getAttribute("opacity")).toBe("1");
  });
});

describe("Rule readout-signature: the font of a readout", () => {
  it("follows a variable that holds a font", () => {
    open("(font p (family 'x')) (font q (family 'y')) (var z font p) (readout r 'a' (font z)) (button b (jump z q))", "mtp-readout r", "mtp-button b");
    const family = () => el("mtp-readout").style.fontFamily;
    expect(family()).toBe("var(--mtp-p-family, x)");
    input("mtp-button", "button").click();
    pass(0.1);
    expect(family()).toBe("var(--mtp-q-family, y)");
  });
});

describe("Rule control-folding", () => {
  it("a control of two views is folded only while both are quiet", () => {
    open(
      "(real k 0) (scene s (circle c)) (canvas v s (on-live (jump k 1))) (canvas w s (on-live (jump k 2))) (canvas u s) (slider z k (from 0) (to 1) (in v w)) (slider y k (from 0) (to 1) (in v u))",
      "mtp-canvas v", "mtp-canvas w", "mtp-canvas u", "mtp-slider z", "mtp-slider y",
    );
    const folded = (n: string) => el(`[name=${n}]`).hasAttribute("data-mtp-folded");
    expect([folded("z"), folded("y")]).toEqual([true, false]);
    let events = 0;
    el("[name=z]").addEventListener("mtp-state", () => events++);
    input("mtp-canvas[name=w]", "switch").click();
    pass(0.5);
    expect([folded("z"), events]).toEqual([false, 0]);
    input("mtp-canvas[name=w]", "switch").click();
    pass(0.5);
    expect([folded("z"), events]).toEqual([true, 0]);
  });
});
