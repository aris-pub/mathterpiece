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
