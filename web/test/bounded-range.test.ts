// A foreach over a range whose length is known only while drawing (docs/spec/core.md, rule
// foreach-bounded-length).
import { describe, expect, it } from "vitest";
import { load } from "./helpers.ts";

describe("a foreach over a range of bounded length", () => {
  it("makes a copy for each item below the length, and none for the others", () => {
    const rt = load("bounded-range");
    const shown = () => [0, 1, 2, 3, 4].map((k) => rt.exists(rt.id(`c-${k}`)));
    expect(shown()).toEqual([true, true, true, false, false]);
    expect(rt.value(rt.id("c-2"), "x")).toBe(2);
    rt.write(rt.id("n"), null, 5);
    expect(shown()).toEqual([true, true, true, true, true]);
    rt.write(rt.id("n"), null, 1);
    expect(shown()).toEqual([true, false, false, false, false]);
  });
});
