// Conformance tests of the rules exists-when (docs/spec/scene.md) and none-only-where-allowed
// (docs/spec/types.md), for a shape that does not exist because an attribute of it is none.
import { describe, expect, it } from "vitest";
import { live } from "../compile.ts";

describe("rule exists-when: a shape declared H|none does not exist while an attribute of it is none", () => {
  it.each([
    ["circle|none a (r (when on 2))", "opacity", 1],
    ["text|none a (when on 'x')", "opacity", 1],
    ["group|none a (circle_)", "rotate", 0],
  ])("(%s)", (shape, attr, value) => {
    const [rt, v] = live(
      `(bool on true) (scene s (${shape})${shape.startsWith("group") ? " (exists-when a on)" : ""}) (real|none o a.${attr}) (bool there (some? a))`,
    );
    expect([v("o"), v("there")]).toEqual([value, true]);
    rt.write(rt.id("on"), null, false);
    expect([v("o"), v("there")]).toEqual([null, false]);
    rt.write(rt.id("on"), null, true);
    expect([v("o"), v("there")]).toEqual([value, true]);
  });

  it("reads points while it works out whether a shape in a turned row exists", () => {
    const [rt, v] = live(
      "(real k 1) (point p [3 4]) (scene s (row w (rotate 90) (circle a) (circle|none b (rotate 45) (r (when (> k 0) (dist p p))))))" +
        " (bool there (some? w.b))",
    );
    expect(v("there")).toBe(true);
    rt.write(rt.id("k"), null, -1);
    expect(v("there")).toBe(false);
  });
});
