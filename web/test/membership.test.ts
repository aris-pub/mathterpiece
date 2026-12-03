// (is X T) worked out while drawing (docs/spec/types.md, rule membership).
import { describe, expect, it } from "vitest";
import { load } from "./helpers.ts";

describe("is", () => {
  it("tells a circle from a point", () => {
    const rt = load("membership");
    expect(rt.value(rt.id("v"), null)).toBe(1);
    expect(rt.value(rt.id("w"), null)).toBe(0);
    rt.write(rt.id("k"), null, 3);
    expect(rt.value(rt.id("v"), null)).toBe(3);
  });

  it("tells an int from a real by its value", () => {
    const rt = load("membership");
    expect(rt.value(rt.id("i"), null)).toBe(true);
    rt.write(rt.id("k"), null, 2.5);
    expect(rt.value(rt.id("i"), null)).toBe(false);
  });
});
