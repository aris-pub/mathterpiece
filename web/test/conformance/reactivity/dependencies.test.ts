// Conformance tests of the rules dependencies, stale-containers, recompute-on-read and
// components-draw-again (docs/spec/reactivity.md).
import { describe, expect, it } from "vitest";
import type { Runtime } from "../../../src/runtime.ts";
import { el, open, pass } from "../accessibility/shared.ts";
import { live } from "../compile.ts";

/** Writes a value, and gives the names of the variables among those given whose slots were told to
 * the listeners as changed. */
function changedBy(rt: Runtime, name: string, value: unknown, among: string[], attr: string | null = null): string[] {
  // A bound container that nothing has read is stale already, so a write tells nothing of it.
  for (const n of among) rt.value(rt.id(n));
  let told = new Set<string>();
  rt.onChange((changed) => (told = changed));
  rt.write(rt.id(name), attr, value);
  return among.filter((n) => [...told].some((k) => k.startsWith(`${rt.id(n)}:`)));
}

describe("rule dependencies", () => {
  it("a chain of reads, and a function that is called", () => {
    const [rt] = live("(real k 1) (real j 1) (func f ((real x)) (+ x k)) (real d (* 2 k)) (real e (+ 1 d)) (real g (f j)) (real h (* 3 j))");
    expect(changedBy(rt, "k", 2, ["d", "e", "g", "h"])).toEqual(["d", "e", "g"]);
    expect(changedBy(rt, "j", 2, ["d", "e", "g", "h"])).toEqual(["g", "h"]);
  });

  it("a read that chooses its container while drawing can read each that it can choose", () => {
    const [rt, v] = live("(int side 0 (>= 0) (<= 1)) (scene s (group g (circle a (x 1)) (circle b (x 2)))) (real d (or? (. (. g side) 'x') 0))");
    expect(v("d")).toBe(1);
    rt.write(rt.id("side"), null, 1);
    expect(v("d")).toBe(2);
    rt.write(rt.id("b"), "x", 7);
    expect(v("d")).toBe(7);
  });

  it("a read of a position depends on the frames that apply to it", () => {
    const [rt, v] = live("(scene s (group g (circle a (x 1)))) (point p a.pos)");
    expect(v("p")).toEqual([1, 0]);
    rt.write(rt.id("g"), "shift-x", 5);
    expect(v("p")).toEqual([6, 0]);
    rt.write(rt.id("g"), "rotate", 90);
    expect((v("p") as number[]).map((n) => Math.round(n * 1e9) / 1e9)).toEqual([5, 1]);
  });
});

describe("rules stale-containers and recompute-on-read", () => {
  it("a write of an equal value makes nothing stale", () => {
    const [rt] = live("(real k 1) (point p [1 2]) (real d (* 2 k)) (real e p.x)");
    expect(changedBy(rt, "k", 1, ["k", "d"])).toEqual([]);
    expect(changedBy(rt, "p", [1, 2], ["p", "e"])).toEqual([]);
  });

  it("a write that the conditions of its target bring back to the old value makes nothing stale", () => {
    const [rt] = live("(real k 5 (<= 5)) (real d (* 2 k))");
    expect(changedBy(rt, "k", 9, ["k", "d"])).toEqual([]);
  });

  it("a value that is not stale is not computed again, and a stale one only when it is read", () => {
    const [rt, v] = live("(real k 3) (real j 0) (list[real] d (map (range 0 5) (fn ((int i)) (* i k)))) (real e (+ j 1))");
    const first = v("d");
    // The same list, and not an equal one computed again.
    expect(v("d")).toBe(first);
    rt.write(rt.id("j"), null, 4);
    expect([v("e"), v("d") === first]).toEqual([5, true]);
    rt.write(rt.id("k"), null, 4);
    const second = v("d");
    expect(second).not.toBe(first);
    expect(v("d")).toBe(second);
  });
});

describe("rule components-draw-again", () => {
  it("each component that reads a changed container, before the next frame", () => {
    const { write, model } = open("(real k 1 (>= 0)) (scene s (circle c (r (* 2 k)))) (canvas v s) (readout r f'{k:.0f}') (slider sl k (from 0) (to 9))", "mtp-canvas v", "mtp-readout r", "mtp-slider sl");
    const shown = () => [el("mtp-canvas circle").getAttribute("r"), el("mtp-readout").textContent, el("mtp-slider [role=slider]").getAttribute("aria-valuenow")];
    expect(shown()).toEqual(["2", "1", "1"]);
    write("k", 3);
    expect(shown()).toEqual(["6", "3", "3"]);
    expect(model.isConnected).toBe(true);
    pass(0.1);
  });
});
