// Conformance tests of the rule written-values (docs/spec/well-formedness.md).
import { describe, expect, it } from "vitest";
import { live } from "../compile.ts";

describe("rule written-values: what a write holds", () => {
  it("a real written to a ratio is held as the exact fraction of its binary64 number", () => {
    const [rt, v] = live(`(ratio q 1/2) (string t (fmt q))`);
    rt.write(rt.id("q"), null, 0.75);
    expect(v("t")).toBe("3/4");
    rt.write(rt.id("q"), null, 0.1);
    expect(v("t")).toBe("3602879701896397/36028797018963968");
  });
});
