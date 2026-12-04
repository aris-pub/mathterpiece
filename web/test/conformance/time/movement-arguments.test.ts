// Conformance tests of the rule movement-arguments (docs/spec/time.md): a movement whose target is
// none writes to nothing. With the rule foreach-bounded-length (docs/spec/core.md), a copy of a
// foreach that is none and comes back holds what it had, so no writer writes to it while it is none.
import { describe, expect, it } from "vitest";
import { Player } from "../../../src/player.ts";
import { live } from "../compile.ts";

const COPIES = "(int n 4 (>= 0) (<= 5)) (foreach i n (real @'t-{i}' 0)) ";

function press(rt: ReturnType<typeof live>[0], button: string, at: number): void {
  new Player(rt, rt.objects[rt.id(button)]!.animation!).seek(at);
}

describe("rule movement-arguments: a target that is none", () => {
  it("a move to a copy that does not exist writes nothing", () => {
    const [rt, v] = live(COPIES + "(button b (move t-3 (to 2)))");
    rt.write(rt.id("n"), null, 2);
    press(rt, "b", 0);
    rt.write(rt.id("n"), null, 4);
    expect(v("t-3")).toBe(0);
  });

  it("a move to a copy that exists writes to it", () => {
    const [rt, v] = live(COPIES + "(button b (move t-3 (to 2)))");
    press(rt, "b", 0);
    expect(v("t-3")).toBe(2);
  });

  it("a move whose copy comes back while it runs writes nothing", () => {
    const [rt, v] = live(COPIES + "(button b (move t-3 (to 2) (duration 1)))");
    rt.write(rt.id("n"), null, 2);
    const player = new Player(rt, rt.objects[rt.id("b")]!.animation!);
    player.seek(0.25);
    rt.write(rt.id("n"), null, 4);
    player.seek(1);
    expect(v("t-3")).toBe(0);
  });

  it("a write of a control to a copy that does not exist writes nothing", () => {
    const [rt, v] = live(COPIES + "(slider w t-3 (from 0) (to 5))");
    rt.write(rt.id("n"), null, 2);
    expect(rt.write(rt.id("t-3"), null, 3)).toBe(false);
    rt.write(rt.id("n"), null, 4);
    expect(v("t-3")).toBe(0);
  });

  it("a move to a shape of a copy that does not exist writes nothing", () => {
    const [rt, v] = live(
      "(int n 4 (>= 0) (<= 5)) (scene s (foreach i n (circle @'c-{i}' (r 1)))) (button b (move c-3.r (to 2)))",
    );
    rt.write(rt.id("n"), null, 2);
    press(rt, "b", 0);
    rt.write(rt.id("n"), null, 4);
    expect(v("c-3", "r")).toBe(1);
  });
});
