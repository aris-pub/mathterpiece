// Conformance tests of the rule dial-value (docs/spec/controls.md).
import { describe, expect, it } from "vitest";
import { el, open, pass } from "../accessibility/shared.ts";

const shown = () => el("mtp-dial .mtp-dial-value").textContent;

describe("rule dial-value", () => {
  it.each([
    ["(modular real 0 360)", "102.65255650055799", "102.7"],
    ["(modular real 0 360)", "40", "40.0"],
    ["(modular real 0 360)", "359.99", "0.0"],
    ["(modular real 0 360)", "359.94", "359.9"],
    ["(modular real 0 1)", "0.28274", "0.283"],
    ["(modular real 0 1)", "0.9996", "0.000"],
    ["(modular real 0 9.99)", "1.23456", "1.235"],
    ["(modular real 0 10)", "1.23456", "1.23"],
    ["(modular real 0 99.9)", "1.23456", "1.23"],
    ["(modular real 0 100)", "1.23456", "1.2"],
    ["(modular real 0 999)", "123.456", "123.5"],
    ["(modular real 0 1000)", "123.456", "123"],
    ["(modular real -180 180)", "-12.3456", "-12.3"],
    ["(modular real -180 180)", "179.99", "-180.0"],
    ["(modular int 0 12)", "7", "7"],
    ["(modular int 0 5000)", "1234", "1234"],
  ])("a dial of %s that holds %s shows %s", (type, value, text) => {
    open(`(${type} t ${value}) (dial d t)`, "mtp-dial d");
    expect(shown()).toBe(text);
  });

  it("the target keeps the value that is not rounded, and a screen reader hears the rounded one", () => {
    const { value } = open("(angle t 10) (dial d t) (button b (jump t 102.65255650055799))", "mtp-dial d", "mtp-button b");
    (el("mtp-button button") as HTMLElement).click();
    pass(0.1);
    expect([shown(), value("t"), el("mtp-dial [role=slider]").getAttribute("aria-valuetext")]).toEqual(["102.7", 102.65255650055799, "102.7"]);
  });
});
