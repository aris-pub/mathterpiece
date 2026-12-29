// Conformance tests of the rule none-ends (docs/spec/time.md): a movement with a duration never
// starts or ends at none, so a fill fades out to #'transparent' and then jumps to none, and fades
// in from #'transparent'.
import { describe, expect, it } from "vitest";
import { Player } from "../../../src/player.ts";
import { compile, live } from "../compile.ts";

/** The fill of c at u of the way through the movement played by the button z. */
function fillAt(source: string, u: number): unknown {
  const [rt, v] = live(source);
  new Player(rt, rt.objects[rt.id("z")]!.effect!).seek(u);
  return v("c", "fill");
}

describe("rule none-ends: a color", () => {
  it.each([
    ["#'red'", "none"],
    ["none", "#'red'"],
  ])("a movement from %s to %s with a duration does not compile", (start, to) => {
    const source = `(scene s (circle c (fill ${start}))) (button z (move c.fill (to ${to}) (duration 1)))`;
    expect(() => compile(source)).toThrow();
  });

  it("moves to #'transparent'", () => {
    const source = "(scene s (circle c (fill #'red'))) (button z (move c.fill (to #'transparent') (duration 1)))";
    expect(fillAt(source, 0.5)).toBe("color(srgb 1 0 0 / 0.5)");
  });

  it.each([
    [0.5, "color(srgb 1 0 0 / 0.5)"],
    [1, null],
  ])("fades out and then jumps to none, at %s", (u, expected) => {
    const source =
      "(scene s (circle c (fill #'red')))" +
      " (button z (in-order (move c.fill (from #'red') (to #'transparent') (duration 1)) (jump c.fill none)))";
    expect(fillAt(source, u)).toBe(expected);
  });

  it.each([
    [0.5, "color(srgb 1 0 0 / 0.5)"],
    [1, "#ff0000ff"],
  ])("fades in from #'transparent', at %s", (u, expected) => {
    const source = "(scene s (circle c (fill none))) (button z (move c.fill (from #'transparent') (to #'red') (duration 1)))";
    expect(fillAt(source, u)).toBe(expected);
  });
});

describe("rule none-ends: a list with an item that is none", () => {
  it("a movement with a duration does not compile", () => {
    const source = `(list[color|none] cs {#'red' none #'000000'}) (button z (move cs (to {#'red' #'blue' #'ffffff'}) (duration 1)))`;
    expect(() => compile(source)).toThrow();
  });
});
