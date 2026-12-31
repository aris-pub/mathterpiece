// Conformance tests of the rules writer-active, shape-hit, dragged-shape, listener-triggers,
// listener-order, event-propagation, stop-propagation, touch-events and drag-by-taps
// (docs/spec/reactivity.md). test/browser/touch.test.ts tests the last two in browsers.
import { describe, expect, it } from "vitest";
import { type MtpModel, runtimeOf } from "../../../src/elements.ts";
import { all, el, input, open, pass, pointer } from "../accessibility/shared.ts";

/** A canvas over the scene, whose listeners add their name to a list of the source. The page has no
 * layout, so one pixel is one unit. */
function figure(scene: string, listeners: string, more = "") {
  const o = open(`(list[string] log {}) ${more} (scene s ${scene}) (canvas v s ${listeners})`, "mtp-canvas v", ...(more.includes("button b") ? ["mtp-button b"] : []));
  const rt = runtimeOf(o.model as MtpModel)!;
  const shape = (name: string) => el(`mtp-canvas [data-mtp-id="${rt.id(name)}"]`);
  const at = (name: string | null) => (name === null ? el("mtp-canvas svg") : shape(name));
  const send = (name: string | null, type: string, x = 0, y = 0, init: PointerEventInit = {}) => {
    pointer(at(name), type, x, y, { pointerType: "mouse", ...init });
    pass(0.05);
  };
  return {
    ...o,
    send,
    log: () => (o.value("log") as string[]).join(" "),
    click: (name: string | null, init: PointerEventInit = {}) => (send(name, "pointerdown", 0, 0, init), send(name, "pointerup", 0, 0, init)),
    get: (name: string, attr: string) => rt.value(rt.id(name), attr),
  };
}
const say = (word: string) => `(jump log (joined log {'${word}'}))`;

describe("rule writer-active", () => {
  it("a writer whose active is false is not triggered, and one that runs goes on", () => {
    const { value, write } = open("(bool on false) (real k 0) (button b (move k (to 2) (duration 2)) (active on))", "mtp-button b");
    input("mtp-button", "button").click();
    pass(0.5);
    expect(value("k")).toBe(0);
    write("on", true);
    input("mtp-button", "button").click();
    pass(1);
    write("on", false);
    pass(1.5);
    expect(value("k")).toBe(2);
  });

  it("a drag goes on until the release when its active becomes false", () => {
    const f = figure("(circle c (r 9))", "(on-drag c c.pos (active on))", "(bool on true)");
    f.send("c", "pointerdown", 0, 0);
    f.send("c", "pointermove", 3, 0);
    f.write("on", false);
    f.send("c", "pointermove", 6, 0);
    expect(f.get("c", "x")).toBe(6);
    f.send("c", "pointerup", 6, 0);
    f.send("c", "pointerdown", 6, 0);
    f.send("c", "pointermove", 9, 0);
    expect(f.get("c", "x")).toBe(6);
  });
});

describe("rules shape-hit and event-propagation", () => {
  const SCENE = "(rect q (width 9) (height 9)) (group g (group h (circle c (r 1))) (circle e))";

  it("an event happens on the shape hit, and then on each group that holds it, from the nearest out", () => {
    const f = figure(SCENE, `(on-click g ${say("g")}) (on-click q ${say("q")}) (on-click c ${say("c")}) (on-click h ${say("h")})`);
    f.click("c");
    expect(f.log()).toBe("c h g");
    f.click("q");
    expect(f.log()).toBe("c h g q");
  });

  it("on each shape declared with a motif that holds it", () => {
    const o = open(`(int n 0) (motif m () (circle c (r 1))) (scene s (m d)) (canvas v s (on-click d (jump n (+ n 1))))`, "mtp-canvas v");
    pointer(el("mtp-canvas circle"), "pointerdown", 0);
    pointer(el("mtp-canvas circle"), "pointerup", 0);
    pass(0.1);
    expect(o.value("n")).toBe(1);
  });

  it("an on-pointermove without a source comes after those on shapes", () => {
    const f = figure(SCENE, `(on-pointermove ${say("canvas")}) (on-pointermove g ${say("g")}) (on-pointermove c ${say("c")})`);
    f.send("c", "pointermove", 0, 0);
    expect(f.log()).toBe("c g canvas");
    f.send(null, "pointermove", 0, 0);
    expect(f.log()).toBe("c g canvas canvas");
  });

  it("a stop-propagation ends the way out", () => {
    const f = figure(SCENE, `(on-click g ${say("g")}) (on-click h ${say("h")} (stop-propagation true)) (on-click c ${say("c")})`);
    f.click("c");
    expect(f.log()).toBe("c h");
  });
});

describe("rule dragged-shape", () => {
  const drag = (f: ReturnType<typeof figure>, name: string) => {
    f.send(name, "pointerdown", 0, 0);
    f.send(name, "pointermove", 4, 0);
    f.send(name, "pointerup", 4, 0);
  };

  it("the innermost shape that is the source of an on-drag", () => {
    const both = figure("(group g (circle c (r 9)))", "(on-drag g g.shift) (on-drag c c.pos)");
    drag(both, "c");
    expect([both.get("c", "x"), both.get("g", "shift-x")]).toEqual([4, 0]);
    const group = figure("(group g (circle c (r 9)))", "(on-drag g g.shift)");
    drag(group, "c");
    expect([group.get("c", "x"), group.get("g", "shift-x")]).toEqual([0, 4]);
  });

  it("only one whose active is true", () => {
    const f = figure("(group g (circle c (r 9)))", "(on-drag g g.shift) (on-drag c c.pos (active false))");
    drag(f, "c");
    expect([f.get("c", "x"), f.get("g", "shift-x")]).toEqual([0, 4]);
  });
});

describe("rule listener-triggers", () => {
  it("the events of a drag, in order", () => {
    const f = figure("(circle c (r 9))", `(on-dragstart c ${say("start")}) (on-drag c (as p) (jump at p.x)) (on-dragend c ${say("end")}) (on-release c ${say("release")})`, "(real at 0)");
    f.send("c", "pointerdown", 1, 0);
    expect(f.log()).toBe("");
    f.send("c", "pointermove", 3, 0);
    expect(f.log()).toBe("start");
    f.send("c", "pointermove", 5, 0);
    expect(f.log()).toBe("start");
    f.send("c", "pointerup", 5, 0);
    expect(f.log().split(" ").sort()).toEqual(["end", "release", "start"]);
  });

  it("an on-dragstart comes before the movement of the on-drag for the same motion", () => {
    const f = figure("(circle c (r 9))", "(on-dragstart c (jump first c.x)) (on-drag c c.pos)", "(real first 9)");
    f.send("c", "pointerdown", 0, 0);
    f.send("c", "pointermove", 4, 0);
    expect([f.value("first"), f.get("c", "x")]).toEqual([0, 4]);
  });

  it("a press and a release with no motion end no drag", () => {
    const f = figure("(circle c (r 9))", `(on-dragstart c ${say("start")}) (on-drag c c.pos) (on-dragend c ${say("end")}) (on-click c ${say("click")})`);
    f.click("c");
    expect(f.log()).toBe("click");
  });

  it("a click is on the innermost shape that holds both the one pressed and the one released", () => {
    const f = figure("(group g (circle c) (circle d (x 5)))", `(on-click c ${say("c")}) (on-click d ${say("d")}) (on-click g ${say("g")})`);
    f.send("c", "pointerdown", 0, 0);
    f.send("d", "pointerup", 5, 0);
    expect(f.log()).toBe("g");
  });

  it("an on-enter and an on-leave of a group, from off all of its shapes", () => {
    const f = figure("(group g (circle c) (circle d (x 5))) (circle o (x 9))", `(on-enter g ${say("in")}) (on-leave g ${say("out")})`);
    const over = (from: string, to: string) => {
      f.send(from, "pointerout", 0, 0, { relatedTarget: el("mtp-canvas svg") });
      f.send(to, "pointerover", 0, 0);
      f.send(to, "pointermove", 0, 0);
    };
    over("o", "c");
    expect(f.log()).toBe("in");
    over("c", "d");
    expect(f.log()).toBe("in");
    over("d", "o");
    expect(f.log()).toBe("in out");
  });
});

describe("rules touch-events and drag-by-taps", () => {
  const finger = { pointerType: "touch", isPrimary: true };
  const rings = () => all("mtp-canvas svg .mtp-selected").length;

  it("a finger drags once it has moved 8 pixels", () => {
    const f = figure("(circle c (r 9))", "(on-drag c c.pos)");
    f.send("c", "pointerdown", 0, 0, finger);
    f.send("c", "pointermove", 7, 0, finger);
    expect(f.get("c", "x")).toBe(0);
    f.send("c", "pointermove", 9, 0, finger);
    expect(f.get("c", "x")).toBeGreaterThan(0);
    f.send("c", "pointerup", 9, 0, finger);
  });

  it("a tap selects a shape, and the next tap drags it there", () => {
    const f = figure("(circle c (r 3))", `(on-dragstart c ${say("start")}) (on-drag c c.pos) (on-dragend c ${say("end")})`);
    f.click("c", finger);
    expect([f.log(), rings()]).toEqual(["", 1]);
    f.send(null, "pointerdown", 20, 0, finger);
    f.send(null, "pointerup", 20, 0, finger);
    expect([f.get("c", "x"), f.log(), rings()]).toEqual([20, "start end", 0]);
  });

  it("a tap on the selected shape ends the selection with no drag", () => {
    const f = figure("(circle c (r 3))", "(on-drag c c.pos)");
    f.click("c", finger);
    f.click("c", finger);
    expect([f.get("c", "x"), rings()]).toEqual([0, 0]);
    f.send(null, "pointerdown", 20, 0, finger);
    f.send(null, "pointerup", 20, 0, finger);
    expect(f.get("c", "x")).toBe(0);
  });

  it("a tap on a shape whose on-drag has a false tap-to-move selects nothing, and a drag still moves it", () => {
    const f = figure("(circle c (r 3))", `(on-drag c c.pos (tap-to-move false)) (on-click c ${say("click")})`);
    f.click("c", finger);
    expect(rings()).toBe(0);
    f.click(null, finger);
    f.send(null, "pointerdown", 20, 0, finger);
    f.send(null, "pointerup", 20, 0, finger);
    expect(f.get("c", "x")).toBe(0);
    f.send("c", "pointerdown", 0, 0, finger);
    f.send("c", "pointermove", 12, 0, finger);
    f.send("c", "pointerup", 12, 0, finger);
    expect(f.get("c", "x")).toBe(12);
  });

  it("a tap on such a shape moves another shape that is selected", () => {
    const f = figure("(circle c (r 3)) (circle e (r 3) (x 30))", "(on-drag c c.pos (tap-to-move false)) (on-drag e e.pos)");
    f.click("e", finger);
    expect(rings()).toBe(1);
    f.send("c", "pointerdown", 2, 0, finger);
    f.send("c", "pointerup", 2, 0, finger);
    expect([f.get("e", "x"), f.get("c", "x"), rings()]).toEqual([32, 0, 0]);
  });

  it("tap-to-move is read at the moment of the tap", () => {
    const f = figure("(circle c (r 3))", "(on-drag c c.pos (tap-to-move on))", "(bool on false)");
    f.click("c", finger);
    expect(rings()).toBe(0);
    f.write("on", true);
    f.click("c", finger);
    expect(rings()).toBe(1);
  });
});
