// Conformance tests of the rule what-a-name-means (docs/spec/evaluation.md), on the page.
import { runtimeOf } from "../../../src/elements.ts";
import { describe, expect, it } from "vitest";
import { compile } from "../compile.ts";
import { input, page, pass, valueOf } from "../controls/shared.ts";

const SOURCE = `(int n 4 (>= 0) (<= 5))
(foreach i n (real @'t-{i}' 0))
(button b (move t-3 (to 2) (duration 1)) (<= t-3 1))`;

describe("rule what-a-name-means: the left side of a guard means the container", () => {
  it("a guard on a copy that exists keeps the writes of its writer within the limit", () => {
    const model = page(`<mtp-button model="m" name="b"></mtp-button>`, compile(SOURCE));
    input("mtp-button", "button").click();
    pass(1.1);
    expect(valueOf(model, "t-3")).toBe(1);
  });

  it("a button whose guard names a copy that does not exist plays with no error", () => {
    const model = page(`<mtp-button model="m" name="b"></mtp-button>`, compile(SOURCE));
    const rt = runtimeOf(model)!;
    rt.write(rt.id("n"), null, 2);
    expect(() => {
      input("mtp-button", "button").click();
      pass(1.1);
    }).not.toThrow();
    // t-2 and t-3 are none while n is 2, and take no writes (Rule foreach-bounded-length).
    expect([0, 1, 2].map((i) => valueOf(model, `t-${i}`))).toEqual([0, 0, null]);
    rt.write(rt.id("n"), null, 4);
    expect([2, 3].map((i) => valueOf(model, `t-${i}`))).toEqual([0, 0]);
  });
});
