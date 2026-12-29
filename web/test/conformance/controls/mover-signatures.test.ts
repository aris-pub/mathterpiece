// Conformance tests of the rule mover-signatures (docs/spec/controls.md).
import { describe, expect, it } from "vitest";
import { schemaProblem } from "../../../src/schema.ts";
import { REAL_0_1, control, mtpc, str, variable } from "./shared.ts";

describe("rule mover-signatures: a mover takes a movement, its effect, which is required", () => {
  it("a button, a play and a stepper with no effect do not match the schema", () => {
    for (const kind of ["button", "play", "stepper"]) {
      const mover = control(kind, "go", { attrs: { label: str("go") } });
      expect(schemaProblem(mtpc(variable("k", REAL_0_1, 0), mover))).not.toBe(null);
    }
  });
});
