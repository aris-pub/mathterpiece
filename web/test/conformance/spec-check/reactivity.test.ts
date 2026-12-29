// Rules of docs/spec/reactivity.md, checked from the text of the spec alone.
import { describe, expect, it } from "vitest";
import { el, input, open, pass, pointer } from "../accessibility/shared.ts";
import { place } from "../controls/shared.ts";
import { runtimeOf } from "../../../src/elements.ts";

type Page = ReturnType<typeof open> & { id: (name: string) => Element; at: (e: Element | string, type: string, x: number, y: number, init?: PointerEventInit) => void; log: () => string };

const BOX = "(x -50) (y -50) (width 100) (height 100)";

/** A page with one canvas and a string log. With no layout, one pixel is one unit of the scene. */
function figure(source: string, ...more: string[]): Page {
  const p = open(`(string log '') ${source}`, "mtp-canvas v", ...more);
  pass(0.1);
  const rt = runtimeOf(p.model)!;
  const id = (name: string) => el(name === "canvas" ? "mtp-canvas svg" : `mtp-canvas [data-mtp-id="${rt.id(name)}"]`);
  return {
    ...p,
    id,
    at: (e, type, x, y, init = {}) => pointer(typeof e === "string" ? id(e) : e, `pointer${type}`, x, -y, init),
    log: () => p.value("log") as string,
  };
}
const says = (word: string) => `(jump log (concat log '${word} '))`;

describe("Rule listener-triggers, Rule listener-order and Rule event-propagation", () => {
  const SRC = `(real n 0) (scene s (group g (circle a (r 5)) (circle b (x 20) (r 5))) (rect q (x -30) (width 4) (height 4)))
    (canvas v ${BOX} s ${["on-release", "on-click", "on-enter", "on-leave", "on-dragstart", "on-dragend"]
      .flatMap((k) => ["g", "a", "b"].map((n) => `(${k} ${n} ${k === "on-dragstart" ? `(jump log (concat log f'dragstart-${n}-{n:.0f} '))` : says(`${k.slice(3)}-${n}`)})`))
      .join(" ")} (on-drag g (jump n (+ n 1))) (on-pointermove a ${says("move-a")}) (on-pointermove g ${says("move-g")}) (on-pointermove ${says("move")}))`;

  it("a press on one member and a release on another clicks the group alone", () => {
    const p = figure(SRC);
    p.at("a", "move", 0, 0);
    p.at("a", "down", 0, 0);
    p.write("log", "");
    p.at("b", "up", 20, 0);
    expect(p.log().split(" ").filter((w) => /release|click/.test(w))).toEqual(["release-b", "release-g", "click-g"]);
  });

  it("a press on a shape and a release on a shape outside its group clicks neither", () => {
    const p = figure(SRC);
    p.at("a", "move", 0, 0);
    p.at("a", "down", 0, 0);
    p.at("q", "up", -30, 0);
    expect(p.log()).not.toContain("click");
  });

  it("the order of the listeners of a drag", () => {
    const p = figure(SRC);
    p.at("a", "move", 0, 0);
    expect(p.log()).toMatch(/^enter-g enter-a /);
    p.write("log", "");
    p.at("a", "down", 0, 0);
    p.at("a", "move", 1, 0);
    expect(p.log().split(" ").filter((w) => !w.startsWith("move"))).toEqual(["dragstart-g-0", ""]);
    expect(p.value("n")).toBe(1);
    p.write("log", "");
    p.at("a", "move", 2, 0);
    expect(p.log()).not.toContain("drag");
    expect(p.value("n")).toBe(2);
    p.write("log", "");
    p.at("a", "up", 2, 0);
    expect(p.log()).toBe("release-a release-g dragend-g click-a click-g ");
  });

  it("the pointer going from one member to the other does not leave the group", () => {
    const p = figure(SRC);
    p.at("a", "move", 0, 0);
    p.write("log", "");
    p.at("b", "move", 20, 0);
    expect(p.log()).toMatch(/^leave-a enter-b /);
    p.write("log", "");
    p.at("canvas", "move", 0, 30);
    expect(p.log()).toMatch(/^leave-b leave-g /);
  });
});

describe("Rule listener-triggers: a press is no motion", () => {
  it("a press of the mouse with no motion triggers no on-pointermove", () => {
    const p = figure(`(real n 0) (scene s (circle a (r 5))) (canvas v ${BOX} s (on-pointermove a (jump n (+ n 1))))`);
    p.at("a", "move", 0, 0);
    expect(p.value("n")).toBe(1);
    p.at("a", "down", 0, 0);
    p.at("a", "up", 0, 0);
    expect(p.value("n")).toBe(1);
  });
});

describe("Rule writer-active and Rule stop-propagation: the value at the moment of the event", () => {
  it("a listener that one event turns off is still triggered by that event", () => {
    const p = figure(`(bool on true) (scene s (group g (circle a (r 5)))) (canvas v ${BOX} s (on-click a (at-once ${says("a")} (jump on false))) (on-click g ${says("g")} (active on)))`);
    p.at("a", "down", 0, 0);
    p.at("a", "up", 0, 0);
    expect(p.log()).toBe("a g ");
    p.at("a", "down", 0, 0);
    p.at("a", "up", 0, 0);
    expect(p.log()).toBe("a g a ");
  });

  it("a listener that one event turns on is not triggered by that event", () => {
    const p = figure(`(bool on false) (scene s (group g (circle a (r 5)))) (canvas v ${BOX} s (on-click a (at-once ${says("a")} (jump on true))) (on-click g ${says("g")} (active on)))`);
    p.at("a", "down", 0, 0);
    p.at("a", "up", 0, 0);
    expect(p.log()).toBe("a ");
  });

  it("a listener that is not active stops nothing", () => {
    const p = figure(`(bool on false) (scene s (group g (group h (circle a (r 5))))) (canvas v ${BOX} s (on-click a ${says("a")} (active on) (stop-propagation true)) (on-click h ${says("h")} (stop-propagation (not on))) (on-click g ${says("g")}))`);
    const click = () => {
      p.write("log", "");
      p.at("a", "down", 0, 0);
      p.at("a", "up", 0, 0);
      return p.log();
    };
    expect(click()).toBe("h ");
    p.write("on", true);
    expect(click()).toBe("a ");
  });

  it("a stopped motion does not reach the on-pointermove with no source, and a stopped release does not stop the click", () => {
    const p = figure(`(scene s (group g (circle a (r 5)))) (canvas v ${BOX} s (on-pointermove a ${says("move-a")} (stop-propagation true)) (on-pointermove ${says("move")}) (on-release a ${says("release-a")} (stop-propagation true)) (on-click g ${says("click-g")}))`);
    p.at("a", "move", 0, 0);
    p.at("a", "move", 0, 1);
    p.at("a", "down", 0, 1);
    p.at("a", "up", 0, 1);
    expect(p.log().replace(/(move-a )+/, "move-a ")).toBe("move-a release-a click-g ");
  });
});

describe("Rule touch-events, Rule touch-enter-leave and Rule drag-by-taps", () => {
  const T = { pointerType: "touch", isPrimary: true };
  const SRC = `(real n 0) (scene s (circle a (r 5)) (rect q (x -30) (width 4) (height 4)) (circle o (x 30) (r 3))) (point at a.pos)
    (canvas v ${BOX} s (on-drag a (as p) (at-once (jump a.pos p) (jump n (+ n 1)))) (on-dragstart a ${says("start")}) (on-dragend a ${says("end")}) (on-click a ${says("click-a")}) (on-click q ${says("click-q")})
      (on-enter a ${says("enter-a")}) (on-leave a ${says("leave-a")}) (on-enter q ${says("enter-q")}) (on-leave q ${says("leave-q")}))`;
  const tap = (p: Page, e: string, x: number, y: number) => {
    p.at(e, "over", x, y, T);
    p.at(e, "down", x, y, T);
    p.at(e, "up", x, y, T);
    p.at(e, "out", x, y, T);
    pass(0.05);
  };
  const words = (p: Page) => p.log().split(" ").filter(Boolean);

  it("two taps drag the shape once, and trigger the other listeners at the second point", () => {
    const p = figure(SRC);
    tap(p, "a", 1, 0);
    expect(p.value("n")).toBe(0);
    p.write("log", "");
    tap(p, "q", -30, 1);
    expect(p.value("n")).toBe(1);
    expect(p.value("at")).toEqual([-31, 1]);
    expect(words(p).filter((w) => !/enter|leave/.test(w))).toEqual(["click-q", "start", "end"].sort((x, y) => words(p).indexOf(x) - words(p).indexOf(y)));
    p.write("log", "");
    tap(p, "q", -30, 1);
    expect(p.value("n")).toBe(1);
  });

  it("a tap that drags does not select the shape that it falls on", () => {
    const p = figure(`(scene s (circle a (r 5)) (circle b (x 30) (r 5))) (point ap a.pos) (point bp b.pos) (canvas v ${BOX} s (on-drag a a.pos) (on-drag b b.pos))`);
    tap(p, "a", 0, 0);
    tap(p, "b", 30, 0);
    expect([p.value("ap"), p.value("bp")]).toEqual([[30, 0], [30, 0]]);
    tap(p, "canvas", 0, 40);
    expect([p.value("ap"), p.value("bp")]).toEqual([[30, 0], [30, 0]]);
  });

  it.each([
    ["a tap on the selected shape", (p: Page) => tap(p, "a", 2, 0)],
    ["a press off the canvas", () => pointer(document.body, "pointerdown", 500, 500, T)],
    ["a press that is not a tap", (p: Page) => {
      p.at("canvas", "down", 20, 20, T);
      p.at("canvas", "move", 30, 20, T);
      p.at("canvas", "up", 30, 20, T);
    }],
  ])("%s ends the selection with no drag", (_, act) => {
    const p = figure(SRC);
    tap(p, "a", 0, 0);
    act(p);
    tap(p, "canvas", 40, 40);
    expect(p.value("n")).toBe(0);
  });

  it("a press of the mouse, which is not a tap, ends the selection", () => {
    const p = figure(SRC);
    tap(p, "a", 0, 0);
    p.at("canvas", "down", 20, 20);
    p.at("canvas", "up", 20, 20);
    tap(p, "canvas", 40, 40);
    expect(p.value("n")).toBe(0);
  });

  it.each<[string, number, string]>([
    ["touch", 20, "click-a"],
    ["touch", 40, ""],
    ["mouse", 20, ""],
  ])("a press of a %s %i pixels from the center of a circle with a radius of 5", (pointerType, x, log) => {
    // A finger may miss a shape by 22 pixels, and a mouse by none (rule shape-hit).
    const p = figure(`(scene s (circle a (r 5))) (canvas v ${BOX} s (on-click a ${says("click-a")}))`);
    place(p.id("a"), -5, -5, 10, 10);
    p.at("canvas", "down", x, 0, { ...T, pointerType });
    p.at("canvas", "up", x, 0, { ...T, pointerType });
    expect(p.log().trim()).toBe(log);
  });

  it("a press of a finger enters, and the next press elsewhere leaves", () => {
    const p = figure(SRC);
    p.at("a", "over", 0, 0, T);
    p.at("a", "down", 0, 0, T);
    expect(words(p)).toEqual(["enter-a"]);
    p.at("a", "up", 0, 0, T);
    p.at("a", "out", 0, 0, T);
    expect(words(p).filter((w) => w.startsWith("leave"))).toEqual([]);
    p.write("log", "");
    p.at("q", "over", -30, 0, T);
    p.at("q", "down", -30, 0, T);
    expect(words(p)).toEqual(["leave-a", "enter-q"]);
    p.at("q", "up", -30, 0, T);
    p.at("q", "out", -30, 0, T);
    p.write("log", "");
    pointer(document.body, "pointerdown", 500, 500, T);
    expect(words(p)).toEqual(["leave-q"]);
  });
});

describe("Rule stale-containers and Rule components-draw-again", () => {
  it("mtp-change is not fired by a write of the value that is held", () => {
    const p = figure(`(real k 0 (>= 0)) (list[real] xs {1 2}) (scene s (circle a (r k))) (canvas v ${BOX} s) (slider z k (from 0) (to 1)) (button b (at-once (jump k 0) (jump xs {1 2.0}))) (button c (jump k 2)) (readout r f'{k:.1f}')`, "mtp-button b", "mtp-button c", "mtp-readout r", "mtp-slider z");
    let n = 0;
    p.model.addEventListener("mtp-change", () => n++);
    input("mtp-button[name=b]", "button").click();
    pass(0.1);
    expect(n).toBe(0);
    input("mtp-button[name=c]", "button").click();
    pass(0.05);
    expect(n).toBe(1);
    expect(p.id("a").getAttribute("r")).toBe("2");
    expect(el("mtp-readout").textContent).toBe("2.0");
    expect(input("mtp-slider", "thumb").getAttribute("aria-valuenow")).toBe("2");
  });
});
