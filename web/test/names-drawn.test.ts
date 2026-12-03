// Names built from strings that are known only while drawing (docs/spec/core.md, rule
// names-from-values).
import { describe, expect, it } from "vitest";
import { load } from "./helpers.ts";

const NAMES = [
  "attr", "pos", "above", "label", "absent", "size", "mark", "inner", "held-value", "width", "spread", "in-let",
  "called", "two", "mapped",
];

describe("a name whose string is known only while drawing", () => {
  it("names the object that the string spells now", () => {
    const rt = load("names-drawn");
    const values = () => NAMES.map((name) => rt.value(rt.id(name), null));
    expect(values()).toEqual([2, [101, 0], [101, 2], "c-1", 6, 3, "m1", 3, 10, 1, [3], 103, 2, 4, [0, 2, 4]]);
    rt.write(rt.id("n"), null, 2);
    expect(values()).toEqual([3, [102, 0], [102, 3], "c-2", null, 4, "m2", 4, 20, 1, [4], 105, 3, 4, [0, 3, 6]]);
    rt.write(rt.id("n"), null, 0);
    expect(values()).toEqual([1, [100, 0], [100, 1], "c-0", 5, 2, "m0", 2, 0, 1, [1, 2], 101, 1, 4, [0, 1, 2]]);
    rt.write(rt.id("b"), null, false);
    expect(rt.value(rt.id("width"), null)).toBe(2);
  });

  it("follows the object that it names", () => {
    const rt = load("names-drawn");
    const held = rt.id("held");
    expect([rt.value(held, "x"), rt.value(held, "r")]).toEqual([101, 2]);
    rt.write(rt.id("c-1"), "r", 7);
    expect([rt.value(held, "r"), rt.value(rt.id("attr"), null)]).toEqual([7, 7]);
    rt.write(rt.id("n"), null, 2);
    expect([rt.value(held, "x"), rt.value(held, "r")]).toEqual([102, 3]);
    rt.write(rt.id("d-2"), "size", 9);
    expect([rt.value(rt.id("size"), null), rt.value(rt.id("inner"), null)]).toEqual([9, 9]);
  });
});
