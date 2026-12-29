// A point read through frames is exact and rounded once (docs/spec/evaluation.md, rules point-reads and
// number-limit): the quick way with pairs of numbers gives what the exact way gives.
import { describe, expect, it } from "vitest";
import { type Step, moved, partsOf } from "../src/correct.ts";

let seed = 7;
const random = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
const pick = <T>(xs: T[]): T => xs[Math.floor(random() * xs.length)]!;
const size = () => pick([random() * 10 - 5, Math.floor(random() * 9) - 4, random() * 1e-9, random() * 1e6]);
const step = (): Step => ({
  scale: [pick([1, 2, 0.1, -3, random() + 0.1]), pick([1, 0.5, 3, random() + 0.1])],
  turn: pick([0, 30, 45, 90, -180, random() * 720 - 360]),
  shift: [size(), size()],
  undone: random() < 0.5,
});

describe("a point moved through frames", () => {
  it("goes back to itself through the frames undone", () => {
    for (let k = 0; k < 200; k++) {
      const steps = Array.from({ length: 1 + Math.floor(random() * 3) }, step).map((s) => ({ ...s, undone: false }));
      const back = [...steps].reverse().map((s) => ({ ...s, undone: true }));
      const p: [number, number] = [size(), size()];
      // Exact both ways, so not one bit is lost.
      expect(moved(partsOf([...steps, ...back]), p)).toEqual([p[0] + 0, p[1] + 0]);
    }
  });

  it("is exact where every number is", () => {
    const frame = (s: Partial<Step>): Step => ({ scale: [1, 1], turn: 0, shift: [0, 0], undone: false, ...s });
    expect(moved(partsOf([frame({ shift: [0.1, 0] })]), [0.2, 0])).toEqual([0.30000000000000004, 0]);
    expect(moved(partsOf([frame({ shift: [0.1, 0] }), frame({ shift: [0.3, 0] })]), [0.2, 0])).toEqual([0.6, 0]);
    expect(moved(partsOf([frame({ turn: 90 })]), [1, 2])).toEqual([-2, 1]);
    expect(moved(partsOf([frame({ turn: 30, scale: [2, 2] })]), [1, 0])).toEqual([Math.sqrt(3), 1]);
    expect(moved(partsOf([frame({ turn: 60 }), frame({ turn: 30 })]), [1, 0])).toEqual([0, 1]);
  });
});
