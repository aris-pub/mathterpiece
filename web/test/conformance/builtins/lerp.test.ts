// Conformance tests of the rules number-functions (docs/spec/builtins.md) and none-propagates
// (docs/spec/evaluation.md): a lerp with a color that is none is none.
import { describe, expect, it } from "vitest";
import { live } from "../compile.ts";

describe("rule none-propagates: lerp", () => {
  it.each([
    ["(lerp a b 0.5)"],
    ["(lerp a red 0.5)"],
    ["(lerp red a 0.5)"],
    ["(lerp a red 1)"],
  ])("%s is none when a and b are none", (call) => {
    const source = "(color|none a none) (color|none b none) (color red #'red') ";
    expect(live(`${source}(color|none v ${call})`)[1]("v")).toBeNull();
  });

  it("is none for each item that is none", () => {
    const [, v] = live("(list[color|none] a {none #'red'} (length 2)) (list[color|none] v (lerp a {none #'red'} 0.5))");
    expect(v("v")).toEqual([null, "#ff0000ff"]);
  });
});
