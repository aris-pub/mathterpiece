// What a canvas draws of a shape while its on-show or its on-hide runs, worked out by hand from
// docs/spec/lifecycle.md. A write to a bool lets one frame of 0.05 seconds pass, so 0.45 seconds
// more lead to the middle of a movement of 1 second.
import { describe, expect, it } from "vitest";
import { type MtpCanvas, runtimeOf } from "../../../src/elements.ts";
import { el, open, pass } from "../accessibility/shared.ts";

const move = (target: string, ends: string) => `(move ${target} ${ends} (duration 1))`;
/** A movement from a value to that of the shape: it has no to. */
const moveIn = (target: string, start: string) => `(in-order (jump ${target} ${start}) (move ${target} (duration 1)))`;
const listener = (kind: string, shape: string, from: number, more = "") =>
  `(${kind} ${shape} (at-once ${["drawn", "opacity"].map((a) => move(`${shape}.${a}`, `(from ${from}) (to ${1 - from})`)).join(" ")} ${more}))`;
const show = (shape: string, more = "") => listener("on-show", shape, 0, more);
const hide = (shape: string, more = "") => listener("on-hide", shape, 1, more);

const near = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e4) / 1e4 + 0 : Array.isArray(v) ? v.map(near) : v);

function figure(scene: string, canvas: string) {
  const o = open(`(motif m () (circle p (r 1))) (bool on false) (scene s (circle z) ${scene}) (canvas v ${canvas})`, "mtp-canvas v");
  const rt = runtimeOf(o.model)!;
  const view = el("mtp-canvas") as MtpCanvas;
  const numbers = (e: Element) => (e.getAttribute("transform") ?? "matrix(1 0 0 1 0 0)").match(/-?[\d.]+(e-?\d+)?/g)!.map(Number);
  return {
    turn: (on: boolean) => o.write("on", on),
    set: (name: string, attr: string, v: unknown) => rt.write(rt.id(name), attr, v),
    drawn: (name: string, attr: string) => near(view.drawnAs(rt.id(name), attr)),
    standIns: () => view.querySelectorAll("[data-mtp-stand-in]").length,
    /** Where the center of the one stand-in is drawn, with every transform around it applied. */
    center: () => {
      const e = view.querySelector("[data-mtp-stand-in]")!;
      let [x, y] = [Number(e.getAttribute("cx")), Number(e.getAttribute("cy"))];
      for (let up: Element = e; up.parentElement!.tagName !== "svg"; up = up.parentElement!) {
        const [a, b, c, d, dx, dy] = numbers(up) as [number, number, number, number, number, number];
        [x, y] = [a * x + c * y + dx, b * x + d * y + dy];
      }
      return near([x, y]);
    },
  };
}

describe("rule stand-in-values", () => {
  it("adds the offsets to the values that the shape holds at each moment", () => {
    const f = figure("(circle d (y -4) (opacity 0.8) (r 2))", `z (when on d) ${show("d", `${move("d.y", "(from -6) (to -2)")} (move d.r (to 3) (duration 0.5))`)}`);
    f.turn(true);
    pass(0.45);
    expect(["y", "opacity", "r", "drawn"].map((a) => f.drawn("d", a))).toEqual([-4, 0.5, 3, 0.5]);
    f.set("d", "y", 0);
    f.set("d", "r", 10);
    f.set("d", "opacity", 0.4);
    pass(0.05);
    // At 0.55 the offsets are 0.2, 1 and -0.25.
    expect(["y", "r", "opacity"].map((a) => f.drawn("d", a))).toEqual([0.2, 11, 0.15]);
  });

  it("moves each point of a shape with no position of its own", () => {
    const f = figure("(line d (from [0 0]) (to [4 0]))", `z (when on d) ${show("d", moveIn("d.pos", "[2 10]"))}`);
    f.turn(true);
    pass(0.45);
    expect([f.drawn("d", "from"), f.drawn("d", "to")]).toEqual([[0, 5], [4, 5]]);
    f.set("d", "to", [8, 0]);
    pass(0.05);
    expect([f.drawn("d", "from"), f.drawn("d", "to")]).toEqual([[0, 4.5], [8, 4.5]]);
  });

  it("moves each stand-in by the shift of its group, from the shift that the group holds", () => {
    const f = figure("(group g (shift [5 0]) (circle a (r 1)))", `z (when on g) ${show("g", moveIn("g.shift", "[5 -4]"))}`);
    f.turn(true);
    pass(0.45);
    expect(f.center()).toEqual([5, -2]);
  });

  it("a group turns and grows about its own origin, also after the group has left", () => {
    const f = figure("(group g (shift [5 0]) (circle a (r 1) (x 2)))", `z (when on g) ${show("g")} ${hide("g", `${move("g.rotate", "(to 180)")} ${move("g.scale-x", "(to 3)")}`)}`);
    f.turn(true);
    pass(1);
    f.turn(false);
    pass(0.45);
    // Halfway the group is turned by 90 degrees, and twice as wide.
    expect(f.center()).toEqual([5, 4]);
    f.set("g", "shift-x", 7);
    pass(0.05);
    f.turn(true);
    pass(0.5);
    expect(f.standIns()).toBe(1);
  });

  it("moves each stand-in of the body of a motif by the x of the shape declared with it", () => {
    const f = figure("(m d (x 3))", `z (when on d) ${show("d", moveIn("d.x", "1"))}`);
    f.turn(true);
    pass(0.45);
    expect(f.center()).toEqual([2, 0]);
  });
});

describe("rules show-and-hide and show-and-hide-sources", () => {
  const GROUP = "(group g (circle a (r 1)) (circle e (r 2)))";

  it("a shape that goes from one item to another stays in the canvas", () => {
    const f = figure(GROUP, `(if on g a) ${show("a")} ${show("e")} ${hide("a")} ${hide("e")}`);
    f.turn(true);
    pass(0.45);
    expect([f.standIns(), f.drawn("a", "opacity"), f.drawn("e", "opacity")]).toEqual([1, 1, 0.5]);
  });

  it("the on-show of a group runs for its first member when that one comes alone", () => {
    const f = figure(GROUP, `e (when on a) ${show("g")}`);
    f.turn(true);
    pass(0.45);
    expect([f.standIns(), f.drawn("a", "opacity"), f.drawn("a", "drawn")]).toEqual([1, 0.5, 0.5]);
  });

  it("and for another member that comes alone", () => {
    const f = figure(GROUP, `a (when on e) ${show("g")}`);
    f.turn(true);
    pass(0.45);
    expect(f.standIns()).toBe(1);
    expect([f.drawn("e", "opacity"), f.drawn("e", "drawn")]).toEqual([0.5, 0.5]);
  });

  it("each shape of a group moves between values of its own", () => {
    // The movement has no to, so each stand-in ends on the opacity of its shape.
    const group = "(group g (circle a (r 1) (opacity 0.4)) (circle e (r 2) (opacity 0.8)))";
    const f = figure(group, `z (when on g) (on-show g (at-once ${moveIn("g.drawn", "0")} ${moveIn("g.opacity", "0")}))`);
    f.turn(true);
    pass(0.45);
    expect([f.drawn("a", "opacity"), f.drawn("e", "opacity")]).toEqual([0.2, 0.4]);
  });
});
