// Conformance tests of the rule button-press (docs/spec/controls.md).
import { describe, expect, it } from "vitest";
import { REAL_0_1, control, input, mtpc, num, page, pass, str, valueOf, variable } from "./shared.ts";

const transition = { kind: "transition", type: "transition", access: "scene", name: null, from: num(0), to: num(1), duration: 1, ease: null, path: null };
const animation = { kind: "animation", type: "animation", access: "scene", name: null, steps: ["move", [0, null], 1, 1, "linear"] };

describe("rule button-press: a press on a button executes its effect from the start", () => {
  it("a press of a button plays its effect from the start", () => {
    const button = control("button", "go", { animation: 2, attrs: { label: str("go") } });
    const model = page(`<mtp-button model="m" name="go"></mtp-button>`, mtpc(variable("k", REAL_0_1, 0), transition, animation, button));
    input("mtp-button", "button").click();
    pass(0.5);
    expect(valueOf(model, "k")).toBeGreaterThan(0.3);
    input("mtp-button", "button").click();
    expect(valueOf(model, "k")).toBe(0);
    pass(1);
    expect(valueOf(model, "k")).toBe(1);
  });
});
