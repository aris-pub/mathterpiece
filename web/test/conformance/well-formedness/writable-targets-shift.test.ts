// Conformance tests of the rule writable-targets (docs/spec/well-formedness.md), for a target that
// stands for several containers: the shift of a shape is its shift-x and its shift-y
// (docs/spec/data-model.md, the part "Objects").
import { describe, expect, it } from "vitest";
import { type MtpCanvas, type MtpModel, define, frames, markSeen, runtimeOf } from "../../../src/elements.ts";
import { Player } from "../../../src/player.ts";
import type { Runtime } from "../../../src/runtime.ts";
import { compile, live } from "../compile.ts";

define();

let queued: ((ms: number) => void)[] = [];
let clock = 0;
frames.request = (callback) => {
  queued.push(callback);
};

/** Moves the page's clock on, frame by frame. */
function pass(seconds: number, step = 0.05): void {
  for (let t = 0; t < seconds - 1e-9; t += step) {
    clock += step * 1000;
    const now = queued;
    queued = [];
    for (const f of now) f(clock);
  }
}

/** The live model of a source with a button b, after its movement has run to the end. */
function pressed(source: string) {
  const [rt, v] = live(source);
  new Player(rt, rt.objects[rt.id("b")]!.animation!).seek(1);
  return { rt, v };
}

describe("rule writable-targets: a write to the shift of a shape", () => {
  it("a movement of the shift moves the shift-x and the shift-y, and a slider writes the shift-x", () => {
    const { rt, v } = pressed(
      "(scene s (circle c (r 1)))\n(button b (move c.shift (to [2 3]) (duration 1)))\n" +
        "(slider f c.shift-x (from 0) (to 5))",
    );
    expect([v("c", "shift-x"), v("c", "shift-y")]).toEqual([2, 3]);
    expect(v("c", "translate")).toEqual([2, 3]);
    rt.write(rt.id("c"), "shift-x", 4);
    expect([v("c", "shift-x"), v("c", "shift-y")]).toEqual([4, 3]);
    expect(v("c", "translate")).toEqual([4, 3]);
  });

  it("a movement of the shift of a group moves the group and leaves its members as they are", () => {
    const { v } = pressed(
      "(scene s (group g (circle c (x 1) (r 1))))\n(button b (move g.shift (to [2 3]) (duration 1)))",
    );
    expect([v("g", "shift-x"), v("g", "shift-y")]).toEqual([2, 3]);
    expect(v("g", "translate")).toEqual([2, 3]);
    expect([v("c", "shift-x"), v("c", "shift-y")]).toEqual([0, 0]);
    expect(v("c", "pos")).toEqual([1, 0]);
  });

  it("a read of the shift is the point of the shift-x and the shift-y", () => {
    const { v } = pressed(
      "(scene s (circle c (r 1)))\n(point p c.shift)\n(button b (move c.shift (to [2 3]) (duration 1)))",
    );
    expect(v("p")).toEqual([2, 3]);
  });
});

describe("rule writable-targets: an on-show that moves the shift of its shape", () => {
  it("moves the stand-in, and leaves the shape where it is", () => {
    queued = [];
    document.body.innerHTML = `<mtp-model id="m"></mtp-model><mtp-canvas model="m" name="v"></mtp-canvas>`;
    const model = document.querySelector("mtp-model") as MtpModel;
    model.doc = compile(
      "(bool show false)\n(scene s (circle c (r 1)))\n" +
        "(canvas v (when show c) (on-show c (at-once (move c.drawn (to 1) (duration 0))\n" +
        "  (move c.opacity (to 1) (duration 0)) (move c.shift (from [-4 0]) (duration 1)))))",
    );
    const rt = runtimeOf(model) as Runtime;
    const canvas = document.querySelector("mtp-canvas") as MtpCanvas;
    markSeen(canvas);
    pass(0.05);
    rt.write(rt.id("show"), null, true);
    pass(0.5);
    const [x, y] = canvas.drawnAs(rt.id("c"), "translate") as number[];
    expect(x).toBeCloseTo(-2, 0);
    expect(y).toBe(0);
    expect(canvas.drawnAs(rt.id("c"), "shift")).toEqual([x, y]);
    expect(rt.value(rt.id("c"), "shift")).toEqual([0, 0]);
    pass(0.6);
    expect(canvas.drawnAs(rt.id("c"), "translate")).toEqual([0, 0]);
  });
});
