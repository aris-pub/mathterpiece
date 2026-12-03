// = and != compare functions by identity (docs/spec/evaluation.md, rules equality-by-content and
// identity): two reads of one function are the same object while drawing, as when folded.
import { describe, expect, it } from "vitest";
import { load } from "./helpers.ts";

describe("= on functions while drawing", () => {
  it("is true for two reads of one function and false for two functions", () => {
    const rt = load("function-identity");
    const v = (name: string) => rt.value(rt.id(name), null);
    expect([v("a"), v("b"), v("c"), v("e"), v("f")]).toEqual([true, true, true, false, false]);
  });

  it("follows a value that changes", () => {
    const rt = load("function-identity");
    const v = (name: string) => rt.value(rt.id(name), null);
    rt.write(rt.id("k"), null, 0);
    expect([v("a"), v("b"), v("c"), v("e"), v("f")]).toEqual([false, false, false, true, true]);
  });
});
