// Conformance tests of the rule number-types (docs/spec/evaluation.md).
import { describe, expect, it } from "vitest";
import { Ratio } from "../../../src/exact.ts";
import { load } from "../../helpers.ts";
import { live } from "../compile.ts";

describe("rule number-types: ints and ratios are exact while drawing", () => {
  it("an int", () => {
    const [, v] = live(`(int a (+ (^ 2 60) 1))`);
    expect(BigInt(v("a") as number)).toBe(2n ** 60n + 1n);
  });

  it("an int and a ratio read from the .mtpc, whose parts are beyond 2^53", () => {
    const rt = load("exact");
    const v = (name: string) => rt.value(rt.id(name), null);
    expect(v("big")).toBe(2n ** 60n + 1n);
    expect(v("third")).toEqual(new Ratio(2n ** 60n, 3n));
    expect(v("parts")).toEqual([new Ratio(1n, 3n), new Ratio(2n ** 70n, 7n)]);
    expect(v("exact")).toBe(true);
  });
});
