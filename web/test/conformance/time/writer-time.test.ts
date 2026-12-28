// Conformance tests of the rules writer-time and group-target-start (docs/spec/time.md).
import { describe, expect, it } from "vitest";
import { frames } from "../../../src/elements.ts";
import { Player } from "../../../src/player.ts";
import { compile, live } from "../compile.ts";
import { page, pass, valueOf } from "../controls/shared.ts";

describe("rule writer-time", () => {
  it("the time of a writer triggered between two frames counts from the trigger", () => {
    const model = page(
      '<mtp-button model="m" name="a"></mtp-button><mtp-button model="m" name="b"></mtp-button>',
      compile("(real j 0) (real k 0) (button a (move j (to 10) (duration 10))) (button b (move k (to 10) (duration 10)))"),
    );
    const click = (name: string) => (document.querySelector(`mtp-button[name=${name}] [data-mtp-input=button]`) as HTMLElement).click();
    const now = frames.now;
    const start = now();
    click("a");
    pass(1, 1);
    // 0.75 seconds after the last frame, and 0.25 before the next.
    frames.now = () => start + 1750;
    click("b");
    frames.now = now;
    pass(1, 1);
    expect(valueOf(model, "j")).toBeCloseTo(2);
    expect(valueOf(model, "k")).toBeCloseTo(0.25);
  });
});

describe("rule group-target-start", () => {
  it("a movement of a spread starts at the value of the first shape that has the attribute", () => {
    const [rt, v] = live("(scene s (group g (rect a) (group h (rect b) (circle c (r 2))) (circle d (r 6)))) (button go (move g.r (to 4) (duration 1)))");
    const player = new Player(rt, rt.objects[rt.id("go")]!.effect!);
    player.seek(0.5);
    expect([v("c", "r"), v("d", "r")]).toEqual([3, 3]);
    player.seek(1);
    expect([v("c", "r"), v("d", "r")]).toEqual([4, 4]);
  });
});
