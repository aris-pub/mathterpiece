// Conformance tests of the rule color-channel-values (docs/spec/evaluation.md).
import { describe, expect, it } from "vitest";
import { live } from "../compile.ts";

describe("rule color-channel-values: a channel of a color is a real that is never rounded", () => {
  // mtp-ydd4.7.133: the runtime rounds each channel of a mix to k / 255.
  it.fails("keeps the exact channels of a mix while drawing", () => {
    const [rt, v] = live(`(real t 0 (>= 0) (<= 1)) (color a (mix #'#000000' #'#050505' t)) (real r a.r)`);
    rt.write(rt.id("t"), null, 0.5);
    expect(v("r")).toBe(2.5 / 255);
  });
});
