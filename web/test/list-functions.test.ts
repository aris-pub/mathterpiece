// The list functions whose arguments are known only while drawing (docs/spec/builtins.md, rules
// list-functions, list-building and list-reading).
import { describe, expect, it } from "vitest";
import { load } from "./helpers.ts";

describe("the list functions", () => {
  it("give the values of the spec", () => {
    const rt = load("list-functions");
    const v = (name: string) => rt.value(rt.id(name), null);
    expect([v("a"), v("b"), v("c")]).toEqual([2, 0, true]);
    expect(v("d")).toEqual([1, 2, 3, 4, 1]);
    expect(v("e")).toEqual([1, 2, 3, 4, 1]);
    expect(v("f")).toEqual([2, 3]);
    expect(v("g")).toEqual([1, 1, 1]);
    expect(v("h")).toEqual([3, 4]);
  });

  it("follow a value that changes", () => {
    const rt = load("list-functions");
    const v = (name: string) => rt.value(rt.id(name), null);
    rt.write(rt.id("k"), null, 9);
    expect([v("a"), v("b"), v("c")]).toEqual([null, null, false]);
    expect(v("f")).toEqual([]);
    rt.write(rt.id("k"), null, -3);
    expect(v("f")).toEqual([2, 3]);
    expect(v("g")).toEqual([-3, -3, -3]);
  });
});
