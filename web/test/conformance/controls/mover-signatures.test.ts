// Conformance tests of the rule mover-signatures (docs/spec/controls.md). The movers keep the
// form of today's .mtpc: each names the animation that is its effect.
import { describe, expect, it } from "vitest";
import { schemaProblem } from "../../../src/schema.ts";
import { REAL_0_1, control, mtpc, num, str, variable } from "./shared.ts";

const transition = { kind: "transition", type: "transition", access: "scene", name: null, from: num(0), to: num(1), duration: 1, ease: null, path: null };
const animation = { kind: "animation", type: "animation", access: "scene", name: null, steps: ["move", [0, null], 1, 1, "linear"] };

describe("rule mover-signatures: a mover takes a movement, its effect, which is required", () => {
  it("a button, a play and a stepper with no effect do not match the schema", () => {
    for (const kind of ["button", "play", "stepper"]) {
      const mover = control(kind, "go", { attrs: { label: str("go") } });
      expect(schemaProblem(mtpc(variable("k", REAL_0_1, 0), transition, animation, mover))).not.toBe(null);
    }
  });
});
