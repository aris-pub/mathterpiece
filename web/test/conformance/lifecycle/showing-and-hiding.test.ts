// Conformance tests of the rules shapes-in-a-canvas, show-and-hide-sources, show-and-hide, stand-ins,
// stand-in-values, show-and-hide-reversed and states-drawn-at-once (docs/spec/lifecycle.md).
import { describe, expect, it } from "vitest";
import { type MtpCanvas, type MtpModel, runtimeOf } from "../../../src/elements.ts";
import { all, el, input, markSeen, open, pass } from "../accessibility/shared.ts";

/** A movement that an on-show or an on-hide of a shape may have, which moves its opacity. */
const fade = (shape: string, from: number, to: number, more = "") =>
  `(at-once (move ${shape}.drawn (from 1) (to 1) (duration 1)) (move ${shape}.opacity (from ${from}) (to ${to}) (duration 1))${more})`;

function figure(source: string, copies = 1) {
  const o = open(source, ...Array.from({ length: copies }, () => "mtp-canvas v"));
  const rt = runtimeOf(o.model as MtpModel)!;
  const at = (name: string) => rt.id(name);
  return {
    ...o,
    shown: (name: string, k = 0) => (all("mtp-canvas")[k]!.querySelector(`[data-mtp-id="${at(name)}"]:not([data-mtp-stand-in])`) !== null),
    standIns: (k = 0) => all("mtp-canvas")[k]!.querySelectorAll("[data-mtp-stand-in]").length,
    drawn: (name: string, attr: string, k = 0) => (all("mtp-canvas")[k] as MtpCanvas).drawnAs(at(name), attr),
  };
}

const SHOWN = "(bool on false) (scene s (circle c) (circle d (r 2) (opacity 0.8)))";

describe("rule shapes-in-a-canvas", () => {
  it("a shape comes and goes with the item that holds it", () => {
    const f = figure(`${SHOWN} (canvas v c (when on d))`);
    expect([f.shown("c"), f.shown("d")]).toEqual([true, false]);
    f.write("on", true);
    expect(f.shown("d")).toBe(true);
    f.write("on", false);
    expect([f.shown("d"), f.standIns()]).toEqual([false, 0]);
  });

  it("a shape that is in the canvas when the page opens does not come into it", () => {
    const f = figure(`(bool on true) (scene s (circle d)) (canvas v (when on d) (on-show d ${fade("d", 0, 1)}))`);
    pass(0.1);
    expect([f.standIns(), f.shown("d")]).toEqual([0, true]);
  });

  it("a shape of a group comes with the group, and goes when it stops existing", () => {
    const f = figure("(bool on false) (bool there true) (scene s (group g (circle|none d) (exists-when d there)) (circle c)) (canvas v c (when on g))");
    f.write("on", true);
    expect(f.shown("d")).toBe(true);
    f.write("there", false);
    expect(f.shown("d")).toBe(false);
  });
});

describe("rules show-and-hide and stand-ins", () => {
  const SOURCE = `${SHOWN} (canvas v c (when on d) (on-show d ${fade("d", 0, 1)}) (on-hide d ${fade("d", 1, 0)}))`;

  it("every copy draws a stand-in while the on-show runs, and then the shape", () => {
    const f = figure(SOURCE, 2);
    f.write("on", true);
    expect([f.standIns(0), f.standIns(1), f.shown("d", 0)]).toEqual([1, 1, false]);
    pass(1.2);
    expect([f.standIns(0), f.standIns(1), f.shown("d", 0), f.shown("d", 1)]).toEqual([0, 0, true, true]);
  });

  it("the stand-in goes on being drawn after the shape has left, until the on-hide ends", () => {
    const f = figure(SOURCE);
    f.write("on", true);
    pass(1.2);
    f.write("on", false);
    pass(0.5);
    expect([f.standIns(), f.shown("d")]).toEqual([1, false]);
    pass(0.7);
    expect(f.standIns()).toBe(0);
  });

  it("neither is triggered in a canvas that is not ready", () => {
    const f = figure(`(real k 0) ${SHOWN} (canvas v c (when on d) (on-view (move k (to 1) (duration 3))) (on-show d ${fade("d", 0, 1)}))`);
    markSeen(el("mtp-canvas"));
    pass(0.5);
    f.write("on", true);
    expect([f.standIns(), f.shown("d")]).toEqual([0, true]);
  });
});

describe("rule show-and-hide-sources", () => {
  it("the on-show of the shape, or else of the nearest group that is the source of one", () => {
    const f = figure(
      `(bool on false) (scene s (circle o) (group g (circle a) (circle e))) (canvas v o (when on g)
(on-show g ${fade("g", 0, 1)}) (on-show a (at-once (move a.drawn (from 1) (to 1) (duration 3)) (move a.opacity (from 0) (to 1) (duration 3)))))`,
    );
    f.write("on", true);
    expect(f.standIns()).toBeGreaterThan(0);
    pass(1.5);
    expect([f.shown("e"), f.shown("a")]).toEqual([true, false]);
    pass(2);
    expect([f.shown("a"), f.standIns()]).toEqual([true, 0]);
  });
});

describe("rule stand-in-values", () => {
  const MOVED = (more: string) =>
    `(bool on false) (scene s (circle c) (circle d (y -4) (fill #'#ff0000'))) (canvas v c (when on d) (on-show d (at-once (move d.drawn (from 0) (to 1) (duration 1)) (move d.opacity (from 0) (to d.opacity) (duration 1)) ${more})))`;

  it("a movement writes an offset from the value of the shape, which the stand-in follows", () => {
    const f = figure(MOVED("(move d.y (from -6) (to d.y) (duration 1))"));
    f.write("on", true);
    expect(f.drawn("d", "y")).toBeCloseTo(-6, 0);
    pass(0.45);
    expect(f.drawn("d", "y")).toBeCloseTo(-5, 1);
  });

  it("a write to the shape while the on-show runs moves the stand-in by as much", () => {
    const f = figure(MOVED("(move d.y (from -6) (to d.y) (duration 1))"));
    f.write("on", true);
    pass(0.45);
    const rt = runtimeOf(f.model as MtpModel)!;
    rt.write(rt.id("d"), "y", -3);
    pass(0.05);
    expect(f.drawn("d", "y") as number).toBeGreaterThan(-4.1);
    pass(0.6);
    expect(rt.value(rt.id("d"), "y")).toBe(-3);
  });

  it("a color is the color that the movement writes, with that of the shape for the end it does not have", () => {
    const f = figure(MOVED("(in-order (jump d.fill #'#0000ff') (move d.fill (duration 1)))"));
    f.write("on", true);
    pass(0.45);
    // Halfway from blue to the red of the shape.
    const [r, g, b] = [...String(f.drawn("d", "fill")).matchAll(/[\d.]+/g)].map((m) => Number(m[0]));
    expect([r!.toFixed(1), g, b!.toFixed(1)]).toEqual(["0.5", 0, "0.5"]);
  });

  it("the stand-in of a shape that stops existing keeps its last values", () => {
    const f = figure(
      `(bool on true) (real k 5) (scene s (circle c) (circle|none d (x k)) (exists-when d on)) (canvas v s (on-hide d ${fade("d", 1, 0)}))`,
    );
    f.write("on", false);
    f.write("k", 9);
    expect(f.drawn("d", "x")).toBe(5);
  });
});

// The position of these shapes is worked out from their points, so it is no attribute that they hold.
const FROM_POINTS: [string, string, string[]][] = [
  ["line", "(from [0 0]) (to [2 1])", ["from", "to"]],
  ["triangle", "(a [0 0]) (b [2 0]) (c [1 3])", ["a", "b", "c"]],
  ["polyline", "(points {[0 0] [2 0] [1 3]})", ["points"]],
  ["polygon", "(points {[0 0] [2 0] [1 3]})", ["points"]],
  ["bezier", "(from [0 0]) (to [2 0]) (controls {[1 3]})", ["from", "to", "controls"]],
];
const GONE_MOVES = [
  "(move T.pos (to [5 6]) (duration 1))",
  "(move T.x (to 5) (duration 1))",
  "(move T.y (from -3) (to 4) (duration 1))",
  "(in-order (move T.x (to 5) (duration 0.5)) (move T.y (to 4) (duration 0.5)))",
  "(jump T.pos [5 6])",
];
const GONE_FRAMES: [string, string][] = [
  ["in the scene", "(group G S)"],
  ["in a group that is turned", "(group G (shift [1 2]) (rotate 30) (scale-x 2) S)"],
  ["with a frame of its own", "(group G S-FRAMED)"],
];

describe("rule stand-in-values: the on-hide of a shape made of points that has stopped existing", () => {
  for (const [kind, args, held] of FROM_POINTS) {
    for (const [where, frame] of GONE_FRAMES) {
      it(`moves the position of a ${kind} ${where} as a button moves it`, () => {
        const put = (name: string, type: string) =>
          frame.replace("G", `g${name}`).replace(/S(-FRAMED)?/, (_, own) => `(${type} ${name} ${args}${own ? " (rotate 30) (shift [1 0])" : ""})`);
        const f = figure(
          `(bool on true) (scene s (circle z) ${GONE_MOVES.map((_, k) => `${put(`c${k}`, `${kind}|none`)} (exists-when c${k} on) ${put(`e${k}`, kind)}`).join(" ")})
(canvas v (x -10) (y -10) (width 20) (height 20) s ${GONE_MOVES.map((m, k) => `(on-hide c${k} ${fade(`c${k}`, 1, 0, ` ${m.replace(/T/g, `c${k}`)}`)})`).join(" ")})
(button b (at-once (wait 1) ${GONE_MOVES.map((m, k) => m.replace(/T/g, `e${k}`)).join(" ")}))`,
        );
        el("mtp-canvas").insertAdjacentHTML("afterend", '<mtp-button model="m" name="b"></mtp-button>');
        const rt = runtimeOf(f.model as MtpModel)!;
        rt.write(rt.id("on"), null, false);
        input("mtp-button", "button").click();
        const round = (v: unknown): unknown => (typeof v === "number" ? Math.round(v * 1e6) / 1e6 + 0 : Array.isArray(v) ? v.map(round) : v);
        for (const step of [0, 0.2, 0.3, 0.25, 0.2]) {
          if (step > 0) pass(step);
          GONE_MOVES.forEach((m, k) => {
            const at = (name: string) => [m, ...held.map((attr) => round(f.drawn(name, attr)))];
            expect(at(`c${k}`)).toEqual(at(`e${k}`));
          });
        }
      });
    }
  }
});

describe("rule show-and-hide-reversed", () => {
  it("the on-hide starts from what the on-show had drawn", () => {
    const f = figure(
      `${SHOWN} (canvas v c (when on d) (on-show d (at-once (move d.drawn (from 0) (to 1) (duration 1)) (move d.opacity (from 0) (to d.opacity) (duration 1)))) (on-hide d (at-once (move d.drawn (to 0) (duration 1)) (move d.opacity (to 0) (duration 1)))))`,
    );
    f.write("on", true);
    pass(0.45);
    const half = f.drawn("d", "drawn") as number;
    expect(half).toBeCloseTo(0.5, 1);
    f.write("on", false);
    expect(f.standIns()).toBe(1);
    expect(f.drawn("d", "drawn") as number).toBeCloseTo(half, 1);
    pass(0.5);
    expect(f.drawn("d", "drawn") as number).toBeLessThan(half / 1.5);
    pass(0.7);
    expect(f.standIns()).toBe(0);
  });
});

describe("rule states-drawn-at-once", () => {
  it("a stepper that sets a state triggers no on-show, and ends those that run", () => {
    const o = open(
      `(int k 0) (scene s (circle c) (circle d)) (canvas v c (when (> k 1) d) (on-show d ${fade("d", 0, 1)}))
(stepper st (in-order (move k (to 2) (duration 0)) (move k (to 3) (duration 1)) (move k (to 0) (duration 1)))) (slider sl k (from 0) (to 5))`,
      "mtp-canvas v",
      "mtp-stepper st",
    );
    const standIns = () => el("mtp-canvas").querySelectorAll("[data-mtp-stand-in]").length;
    const circles = () => el("mtp-canvas").querySelectorAll("circle").length;
    // Dot 2 sets state 1, in which k is 2, and then plays step 2.
    input("mtp-stepper", "dot-2").click();
    pass(0.1);
    expect([standIns(), circles()]).toEqual([0, 2]);
    o.write("k", 0);
    pass(0.1);
    o.write("k", 4);
    expect(standIns()).toBe(1);
    input("mtp-stepper", "dot-2").click();
    pass(0.1);
    expect([standIns(), circles()]).toEqual([0, 2]);
  });
});
