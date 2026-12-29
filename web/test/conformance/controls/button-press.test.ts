// Conformance tests of the rule button-press (docs/spec/controls.md).
import { describe, expect, it } from "vitest";
import { REAL_0_1, control, input, move, mtpc, page, pass, str, valueOf, variable } from "./shared.ts";

describe("rule button-press: a press on a button executes its effect from the start", () => {
  it("a press of a button plays its effect from the start", () => {
    const button = control("button", "go", { effect: move([0, null], 1, 1), attrs: { label: str("go") } });
    const model = page(`<mtp-button model="m" name="go"></mtp-button>`, mtpc(variable("k", REAL_0_1, 0), button));
    input("mtp-button", "button").click();
    pass(0.5);
    expect(valueOf(model, "k")).toBeGreaterThan(0.3);
    const before = valueOf(model, "k");
    input("mtp-button", "button").click();
    expect(valueOf(model, "k")).toBe(before);
    pass(1);
    expect(valueOf(model, "k")).toBe(1);
  });
});
