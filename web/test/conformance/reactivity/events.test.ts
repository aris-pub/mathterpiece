// Conformance tests of the rules writer-active, shape-hit, dragged-shape, listener-triggers,
// listener-order, event-propagation, stop-propagation, touch-events and drag-by-taps
// (docs/spec/reactivity.md). test/browser/touch.test.ts tests the last two in browsers.
import { describe, expect, it } from "vitest";
import { type MtpModel, runtimeOf } from "../../../src/elements.ts";
import { all, el, input, open, pass, pointer } from "../accessibility/shared.ts";

/** A canvas over the scene, whose listeners add their name to a list of the source. The page has no
 * layout, so one pixel is one unit. */
function figure(scene: string, listeners: string, more = "", args = "") {
  const o = open(`(list[string] log {}) ${more} (scene s ${scene}) (canvas v ${args} s ${listeners})`, "mtp-canvas v", ...(more.includes("button b") ? ["mtp-button b"] : []));
  const rt = runtimeOf(o.model as MtpModel)!;
  const shape = (name: string) => el(`mtp-canvas [data-mtp-id="${rt.id(name)}"]`);
  const at = (name: string | null) => (name === null ? el("mtp-canvas svg") : shape(name));
  const send = (name: string | null, type: string, x = 0, y = 0, init: PointerEventInit = {}) => {
    pointer(at(name), type, x, y, { pointerType: "mouse", ...init });
    pass(0.05);
  };
  return {
    ...o,
    shape,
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

  describe("a press off the canvas is no press on the shape that was pressed before it", () => {
    const off = (type: string) => pointer(document.body, type, 500, 500, { pointerType: "mouse" });

    it.each([
      ["a shape", "(rect q (width 9) (height 9))", "q", "q"],
      ["a group that holds the shape", "(group g (rect q (width 9) (height 9)))", "q", "g"],
      ["a group that holds the two shapes", "(group g (rect q (width 9) (height 9)) (circle c))", "c", "g"],
    ])("for an on-click on %s", (_, scene, released, source) => {
      const f = figure(scene, `(on-click ${source} ${say("click")}) (on-click ${say("canvas")})`);
      f.send("q", "pointerdown");
      off("pointerup");
      off("pointerdown");
      f.send(released, "pointerup");
      expect(f.log()).toBe("");
      f.click("q");
      expect(f.log()).toBe("click canvas");
    });

    it("the drag of a shape off the canvas and back on it is still a click", () => {
      const f = figure("(rect q (width 9) (height 9))", `(on-drag q q.pos) (on-click q ${say("click")})`);
      f.send("q", "pointerdown", 0, 0);
      pointer(document.body, "pointermove", 500, 500, { pointerType: "mouse" });
      f.send("q", "pointerup", 0, 0);
      expect(f.log()).toBe("click");
    });
  });

  describe("only the main button triggers listeners", () => {
    const SCENE = "(group g (circle c (r 1)))";
    const CLICKS = `(on-click c ${say("c")}) (on-click g ${say("g")}) (on-click ${say("canvas")})`;

    it.each([
      ["the right button", 2, {}],
      ["the middle button", 1, {}],
      ["the back button", 3, {}],
      ["the button on the side of a pen", 2, { pointerType: "pen" }],
    ])("not %s", (_, button, init) => {
      const f = figure(SCENE, CLICKS);
      f.click("c", { button, ...init });
      f.click(null, { button, ...init });
      expect(f.log()).toBe("");
      f.click("c");
      expect(f.log()).toBe("c g canvas");
    });

    it("a press of another button on the shape ends a press of the main one that was released off the canvas", () => {
      const f = figure(SCENE, CLICKS);
      f.send("c", "pointerdown");
      pointer(document.body, "pointerup", 500, 500, { pointerType: "mouse" });
      f.click("c", { button: 2 });
      expect(f.log()).toBe("");
    });

    it("another button that is pressed and released while the main one is down changes nothing", () => {
      const f = figure(SCENE, CLICKS);
      f.send("c", "pointerdown", 0, 0, { buttons: 1 });
      f.send("c", "pointermove", 0, 0, { button: 2, buttons: 3 });
      f.send("c", "pointermove", 0, 0, { button: 2, buttons: 1 });
      f.send("c", "pointerup");
      expect(f.log()).toBe("c g canvas");
    });

    describe("nor a drag, a pan or an on-release", () => {
      const DRAG = `(on-dragstart c ${say("start")}) (on-drag c c.pos) (on-dragend c ${say("end")}) (on-release c ${say("release")})`;
      const box = () => el("mtp-canvas svg").getAttribute("viewBox");

      it.each([
        ["the right button", 2, {}],
        ["the middle button", 1, {}],
        ["the button on the side of a pen", 2, { pointerType: "pen" }],
      ])("with %s", (_, button, init) => {
        const f = figure("(circle c (r 9))", DRAG, "", "(pan true)");
        const before = box();
        for (const name of ["c", null]) {
          f.send(name, "pointerdown", 0, 0, { button, ...init });
          f.send(name, "pointermove", 30, 0, { button: -1, buttons: 2, ...init });
          f.send(name, "pointerup", 30, 0, { button, ...init });
        }
        f.send("c", "pointerup", 30, 0, { button, ...init });
        expect([f.get("c", "x"), f.log(), box()]).toEqual([0, "", before]);
        f.send("c", "pointerdown", 0, 0);
        f.send("c", "pointermove", 4, 0);
        f.send("c", "pointerup", 4, 0);
        expect([f.get("c", "x"), f.log()]).toEqual([4, "start release end"]);
        f.send(null, "pointerdown", 50, 0);
        f.send(null, "pointermove", 80, 0);
        f.send(null, "pointerup", 80, 0);
        expect(box()).not.toBe(before);
      });

      it("and the browser does its own action for that press", () => {
        const f = figure("(circle c (r 9))", DRAG, "", "(pan true)");
        const press = (button: number) => {
          const event = new PointerEvent("pointerdown", { bubbles: true, cancelable: true, pointerId: 1, pointerType: "mouse", button });
          f.shape("c").dispatchEvent(event);
          f.send("c", "pointerup", 0, 0, { button });
          return event.defaultPrevented;
        };
        expect([press(2), press(0)]).toEqual([false, true]);
      });

      it("a release of the main button that was pressed off the canvas triggers on-release", () => {
        const f = figure("(circle c (r 9))", DRAG);
        f.click("c", { button: 2 });
        pointer(document.body, "pointerdown", 500, 500, { pointerType: "mouse" });
        f.send("c", "pointerup");
        expect(f.log()).toBe("release");
      });
    });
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

describe("an on-click without a source", () => {
  const SCENE = "(rect q (width 9) (height 9)) (group g (circle c (r 1)) (circle e))";
  const finger = { pointerType: "touch", isPrimary: true };
  const cursor = () => (el("mtp-canvas svg") as HTMLElement).style.cursor;
  const touchAction = () => (el("mtp-canvas svg") as HTMLElement).style.touchAction;

  it.each([["the mouse", {}], ["a finger", finger]])("is triggered by a click of %s on a shape and beside all shapes", (_, init) => {
    const f = figure(SCENE, "(on-click (jump n (+ n 1)))", "(int n 0)");
    f.click("c", init);
    expect(f.value("n")).toBe(1);
    f.click(null, init);
    expect(f.value("n")).toBe(2);
  });

  it("comes after those on the shape and on the groups that hold it, wherever it is written", () => {
    const f = figure(SCENE, `(on-click ${say("canvas")}) (on-click g ${say("g")}) (on-click c ${say("c")})`);
    f.click("c");
    expect(f.log()).toBe("c g canvas");
    f.click("q");
    expect(f.log()).toBe("c g canvas canvas");
  });

  it("is not triggered when a listener on a shape stops the click", () => {
    const f = figure(SCENE, `(on-click ${say("canvas")}) (on-click g ${say("g")} (stop-propagation on)) (on-click c ${say("c")})`, "(bool on true)");
    f.click("c");
    expect(f.log()).toBe("c g");
    f.click("q");
    expect(f.log()).toBe("c g canvas");
    f.write("on", false);
    f.click("c");
    expect(f.log()).toBe("c g canvas c g canvas");
  });

  it("is triggered by a press on one shape and a release on another that no group holds with it", () => {
    const f = figure(SCENE, `(on-click ${say("canvas")}) (on-click c ${say("c")}) (on-click q ${say("q")})`);
    f.send("c", "pointerdown");
    f.send("q", "pointerup");
    expect(f.log()).toBe("canvas");
  });

  it("is triggered after a drag of a shape and after a pan, as an on-click on a group is", () => {
    const f = figure("(group g (circle c (r 1)))", `(on-drag c c.pos) (on-dragend c ${say("end")}) (on-click g ${say("g")}) (on-click ${say("canvas")})`, "", "(pan true)");
    f.send("c", "pointerdown", 0, 0);
    f.send(null, "pointermove", 30, 0);
    f.send("c", "pointerup", 30, 0);
    expect(f.log()).toBe("end g canvas");
    f.send(null, "pointerdown", 50, 50);
    f.send(null, "pointermove", 80, 50);
    f.send(null, "pointerup", 80, 50);
    expect(f.log()).toBe("end g canvas canvas");
  });

  it("needs the press on the canvas too", () => {
    const f = figure(SCENE, `(on-click ${say("canvas")})`);
    f.send(null, "pointerup");
    expect(f.log()).toBe("");
    // A press on the canvas whose release is elsewhere, and then a press elsewhere whose release is on
    // the canvas, are no click.
    f.send(null, "pointerdown");
    pointer(document.body, "pointerup", 500, 500, { pointerType: "mouse" });
    pointer(document.body, "pointerdown", 500, 500, { pointerType: "mouse" });
    f.send(null, "pointerup");
    expect(f.log()).toBe("");
    f.click(null);
    expect(f.log()).toBe("canvas");
  });

  it("is not triggered by a finger that the browser takes to scroll the page", () => {
    const f = figure(SCENE, `(on-click ${say("canvas")})`);
    f.send(null, "pointerdown", 0, 0, finger);
    f.send(null, "pointercancel", 0, 0, finger);
    f.send(null, "pointerup", 0, 0, finger);
    expect(f.log()).toBe("");
    f.click(null, finger);
    expect(f.log()).toBe("canvas");
  });

  it("two fingers trigger it once, at the first release", () => {
    const f = figure("(group g (circle c (r 1)))", `(on-click g ${say("g")}) (on-click ${say("canvas")})`);
    f.send("c", "pointerdown", 0, 0, finger);
    f.send("c", "pointerdown", 5, 0, { ...finger, isPrimary: false, pointerId: 2 });
    f.send("c", "pointerup", 5, 0, { ...finger, isPrimary: false, pointerId: 2 });
    f.send("c", "pointerup", 0, 0, finger);
    expect(f.log()).toBe("g canvas");
  });

  it("a finger near a shape with an on-click is on that shape first", () => {
    const f = figure("(circle c (r 1))", `(on-click c ${say("c")}) (on-click ${say("canvas")})`);
    f.shape("c").getBoundingClientRect = () => new DOMRect(-1, -1, 2, 2);
    f.click(null, finger);
    expect(f.log()).toBe("c canvas");
  });

  it("the second tap of a drag by taps triggers it, as every other listener at that point", () => {
    const f = figure("(circle c (r 3))", `(on-drag c c.pos) (on-click (jump n (+ n 1)))`, "(int n 0)");
    f.click("c", finger);
    f.send(null, "pointerdown", 20, 0, finger);
    f.send(null, "pointerup", 20, 0, finger);
    expect([f.get("c", "x"), f.value("n")]).toEqual([20, 2]);
  });

  it("follows its active, its guards and its movement", () => {
    const f = figure(SCENE, "(on-click (as at) (jump k (+ k 2)) (active on) (<= k 3))", "(real k 0) (bool on false)");
    f.click(null);
    expect([f.value("k"), cursor(), touchAction()]).toEqual([0, "", ""]);
    f.write("on", true);
    expect([cursor(), touchAction()]).toEqual(["pointer", ""]);
    f.click(null);
    f.click("c");
    expect(f.value("k")).toBe(3);
  });

  it("is heard only in the canvas that holds it, and only once a quiet copy is live", () => {
    const two = open(
      "(int n 0) (int l 0) (scene s (circle c)) (canvas v s (on-click (jump n (+ n 1))) (on-live (jump l 1))) (canvas w s)",
      "mtp-canvas v",
      "mtp-canvas w",
    );
    const click = (name: string) => {
      const svg = el(`mtp-canvas[name=${name}] svg`);
      pointer(svg, "pointerdown", 0);
      pointer(svg, "pointerup", 0);
      pass(0.05);
    };
    const look = (name: string) => (el(`mtp-canvas[name=${name}] svg`) as HTMLElement).style.cursor;
    click("v");
    expect([two.value("n"), look("v")]).toEqual([0, ""]);
    el("mtp-canvas[name=v] [data-mtp-input=switch]").click();
    pass(0.05);
    // The switch is over the canvas, and a click on it is no click on the canvas.
    expect([two.value("n"), look("v"), look("w")]).toEqual([0, "pointer", ""]);
    click("w");
    expect(two.value("n")).toBe(0);
    click("v");
    expect(two.value("n")).toBe(1);
  });

  it("executes a movement that takes time", () => {
    const f = figure(SCENE, "(on-click (move k (to (+ k 1)) (duration 1)))", "(real k 0)");
    f.click(null);
    pass(2);
    expect(f.value("k")).toBe(1);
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
