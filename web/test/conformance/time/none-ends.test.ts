// Conformance tests of the rule none-ends (docs/spec/time.md), for the movement of a color.
import { describe, expect, it } from "vitest";
import { Player } from "../../../src/player.ts";
import { live } from "../compile.ts";

/** The fill of c halfway through a movement of it. */
function halfway(start: string, to: string): unknown {
  const [rt, v] = live(`(scene s (circle c (fill ${start}))) (button z (move c.fill (to ${to}) (duration 1)))`);
  new Player(rt, rt.objects[rt.id("z")]!.animation!).seek(0.5);
  return v("c", "fill");
}

describe("rule none-ends: a color", () => {
  it.each([
    ["#'red'", "none", null],
    ["none", "#'red'", "#ff0000ff"],
    ["#'red'", "#'transparent'", "#ff000080"],
  ])("moves from %s to %s", (start, to, expected) => {
    expect(halfway(start, to)).toBe(expected);
  });
});

// A list of colors moves along its path, lerp, and lerp is none for an item that is none at either
// end (docs/spec/builtins.md, rule number-functions, and docs/spec/evaluation.md, rule
// none-propagates). The last write is the value of the path at 1 (rule movement-value).
describe("rule movement-value: an item of a list of colors that is none", () => {
  const SOURCE = `(list[color|none] cs {#'red' none #'000000'}) (button z (move cs (to {none #'blue' #'ffffff'}) (duration 1)))`;

  it.each([
    [0.5, [null, null, "#808080ff"]],
    [1, [null, null, "#ffffffff"]],
  ])("at %s of the way", (u, expected) => {
    const [rt, v] = live(SOURCE);
    new Player(rt, rt.objects[rt.id("z")]!.animation!).seek(u);
    expect(v("cs")).toEqual(expected);
  });
});
